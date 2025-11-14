import os
import datetime
import jwt
import threading
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS

# =====================================================
# CONFIGURAÇÃO DO BANCO E DO FLASK
# =====================================================

database_url = os.environ.get('DATABASE_URL', 'sqlite:///dietapi.db')
if database_url.startswith('postgres://'):
    database_url = database_url.replace('postgres://', 'postgresql://', 1)

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'chave_secreta_local_android')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ✅ CORS liberado para todas as rotas/origens e com headers/métodos comuns
CORS(app, resources={r"/*": {"origins": "*"}}, supports_credentials=True)

@app.after_request
def add_cors_headers(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, PATCH, DELETE, OPTIONS'
    return response

# =====================================================
# MODELO DO USUÁRIO
# =====================================================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(80), nullable=False)
    monthly_budget = db.Column(db.Float, default=0.0)

    def to_dict(self):
        return {
            'id': self.id,
            'email': self.email,
            'monthly_budget': self.monthly_budget
        }

with app.app_context():
    db.create_all()

# =====================================================
# AUTENTICAÇÃO
# =====================================================

def token_required(f):
    def wrapper(*args, **kwargs):
        token = None
        if 'Authorization' in request.headers:
            parts = request.headers['Authorization'].split(" ")
            if len(parts) == 2 and parts[0].lower() == 'bearer':
                token = parts[1]

        if not token:
            return jsonify({'message': 'Token ausente!'}), 401

        try:
            data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=["HS256"])
            current_user = User.query.filter_by(email=data['email']).first()
        except jwt.ExpiredSignatureError:
            return jsonify({'message': 'Token expirado.'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'message': 'Token inválido.'}), 401

        return f(current_user, *args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

# =====================================================
# ROTAS DE AUTENTICAÇÃO
# =====================================================

@app.route('/api/register', methods=['POST'])
def register():
    try:
        data = request.get_json(silent=True) or {}
        email = data.get('email')
        password = data.get('password')
        monthly_budget = data.get('monthly_budget', 0.0)

        if not email or not password:
            return jsonify({'message': 'Email e senha são obrigatórios'}), 400

        if User.query.filter_by(email=email).first():
            return jsonify({'message': 'Usuário já existe'}), 409

        user = User(email=email, password=password, monthly_budget=float(monthly_budget))
        db.session.add(user)
        db.session.commit()

        token_payload = {'email': user.email, 'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)}
        token = jwt.encode(token_payload, app.config['SECRET_KEY'], algorithm="HS256")

        return jsonify({'message': 'Usuário criado com sucesso', 'token': token, 'profile': user.to_dict()}), 201
    except Exception as e:
        print(f"[ERRO] /api/register: {e}")
        return jsonify({'message': 'Erro interno do servidor.'}), 500


@app.route('/api/login', methods=['POST'])
def login():
    try:
        data = request.get_json(silent=True) or {}
        email = data.get('email')
        password = data.get('password')

        if not email or not password:
            return jsonify({'message': 'Credenciais ausentes'}), 400

        user = User.query.filter_by(email=email).first()
        if user and user.password == password:
            token_payload = {'email': user.email, 'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=24)}
            token = jwt.encode(token_payload, app.config['SECRET_KEY'], algorithm="HS256")
            return jsonify({'message': 'Login bem-sucedido', 'token': token, 'profile': user.to_dict()}), 200

        return jsonify({'message': 'Credenciais inválidas'}), 401
    except Exception as e:
        print(f"[ERRO] /api/login: {e}")
        return jsonify({'message': 'Erro interno do servidor.'}), 500


@app.route('/api/profile', methods=['GET'])
@token_required
def get_profile(current_user):
    return jsonify({'profile': current_user.to_dict()}), 200

# =====================================================
# HEALTHCHECK
# =====================================================

@app.route('/api/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"}), 200

# =====================================================
# GERAÇÃO DE DIETA
# =====================================================

@app.route('/api/generate_diet', methods=['POST'])
def generate_diet():
    try:
        data = request.get_json(silent=True) or {}

        gender = data.get('gender', 'male')
        age = float(data.get('age', 25))
        weight = float(data.get('weight', 70))
        height = float(data.get('height', 170))
        goal = data.get('goal', 'maintain')
        activity = data.get('activity_level', 'moderate')
        budget = float(data.get('monthly_budget', 600.0))
        restrictions = data.get('restrictions', '')

        # BMR (Mifflin-St Jeor)
        bmr = (10 * weight) + (6.25 * height) - (5 * age)
        bmr += 5 if gender == 'male' else -161

        activity_factor = {
            'sedentary': 1.2,
            'light': 1.375,
            'moderate': 1.55,
            'active': 1.725,
            'very_active': 1.9
        }.get(activity, 1.55)

        daily_calories = bmr * activity_factor
        if goal == 'weight_loss':
            daily_calories -= 400
        elif goal == 'gain_muscle':
            daily_calories += 300

        proteins = (daily_calories * 0.25) / 4
        carbs = (daily_calories * 0.50) / 4
        fat = (daily_calories * 0.25) / 9

        meals = [
            {"name": "Café da Manhã", "foods": ["Ovos mexidos", "Pão integral", "Mamão"], "calories": 450, "cost": 8.50},
            {"name": "Almoço", "foods": ["Arroz", "Feijão", "Frango grelhado", "Salada"], "calories": 700, "cost": 12.00},
            {"name": "Lanche", "foods": ["Iogurte natural", "Aveia"], "calories": 300, "cost": 5.00},
            {"name": "Jantar", "foods": ["Peixe grelhado", "Legumes", "Batata doce"], "calories": 550, "cost": 10.00}
        ]

        total_cost = sum(m['cost'] for m in meals)

        return jsonify({
            "daily_calories": round(daily_calories, 1),
            "total_daily_cost": round(total_cost, 2),
            "total_proteins": round(proteins, 1),
            "total_carbs": round(carbs, 1),
            "total_fat": round(fat, 1),
            "meals": [
                {
                    "name": m["name"],
                    "foods": [{"name": f, "portion": "1 porção"} for f in m["foods"]],
                    "calories": m["calories"],
                    "cost": m["cost"]
                } for m in meals
            ],
            "generated_by": "flask_api"
        }), 200

    except Exception as e:
        print(f"[ERRO] /api/generate_diet: {e}")
        return jsonify({"error": "Erro ao gerar plano de dieta"}), 500

# =====================================================
# HOME
# =====================================================

@app.route('/', methods=['GET'])
def home():
    return "API DietAFácil está rodando no Android via Flask!", 200

# =====================================================
# ENTRADA PARA ANDROID (se usar Chaquopy)
# =====================================================

def start_server_entrypoint():
    try:
        def run_flask():
            port = int(os.environ.get('PORT', 5000))
            app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False)
        threading.Thread(target=run_flask, daemon=True).start()
        return "Servidor Flask iniciado com sucesso via Chaquopy!"
    except Exception as e:
        return f"Falha ao iniciar o Flask: {e}"

# Execução direta (útil em testes locais)
if __name__ == "__main__":
    port = int(os.environ.get('PORT', 8080))  # Cloud Run usa 8080
    app.run(host='0.0.0.0', port=port)
