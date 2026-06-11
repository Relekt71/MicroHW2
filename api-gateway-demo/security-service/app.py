from flask import Flask, request, jsonify
from functools import wraps
import jwt
import datetime
import uuid

app = Flask(__name__)

JWT_SECRET = "your-secret-key-change-in-production"
JWT_EXPIRATION_DELTA = datetime.timedelta(hours=24)

# Хранилище пользователей (в реальной жизни - база данных)
users_db = {}

def token_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        token = request.headers.get('Authorization')
        
        if not token:
            return jsonify({'error': 'Token is missing'}), 401
        
        if token.startswith('Bearer '):
            token = token[7:]
        
        try:
            data = jwt.decode(token, JWT_SECRET, algorithms=['HS256'])
            current_user = data.get('sub')
        except jwt.ExpiredSignatureError:
            return jsonify({'error': 'Token has expired'}), 401
        except jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401
        
        return f(current_user, *args, **kwargs)
    
    return decorated

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'}), 200

@app.route('/v1/user', methods=['POST'])
def register():
    data = request.get_json()
    
    if not data or 'login' not in data or 'password' not in data:
        return jsonify({'error': 'Login and password required'}), 400
    
    login = data['login']
    password = data['password']
    
    if login in users_db:
        return jsonify({'error': 'User already exists'}), 409
    
    user_id = str(uuid.uuid4())
    users_db[login] = {
        'id': user_id,
        'login': login,
        'password': password,
        'created_at': datetime.datetime.now().isoformat()
    }
    
    return jsonify({
        'id': user_id,
        'login': login,
        'message': 'User created successfully'
    }), 201

@app.route('/v1/token', methods=['POST'])
def login():
    data = request.get_json()
    
    if not data or 'login' not in data or 'password' not in data:
        return jsonify({'error': 'Login and password required'}), 400
    
    login = data['login']
    password = data['password']
    
    user = users_db.get(login)
    if not user or user['password'] != password:
        return jsonify({'error': 'Invalid credentials'}), 401
    
    # Создаем JWT токен
    payload = {
        'sub': login,
        'iat': datetime.datetime.utcnow(),
        'exp': datetime.datetime.utcnow() + JWT_EXPIRATION_DELTA
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    
    return jsonify({
        'token': token,
        'expires_in': JWT_EXPIRATION_DELTA.total_seconds()
    }), 200

@app.route('/v1/token/validation/', methods=['GET'])
@token_required
def validate_token(current_user):
    return jsonify({
        'valid': True,
        'user': current_user,
        'message': 'Token is valid'
    }), 200

@app.route('/v1/user', methods=['GET'])
@token_required
def get_user_info(current_user):
    user = users_db.get(current_user)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    return jsonify({
        'id': user['id'],
        'login': user['login'],
        'created_at': user['created_at']
    }), 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=False)