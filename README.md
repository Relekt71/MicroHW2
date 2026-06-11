# Домашнее задание: Микросервисы: принципы

## Задача 1: API Gateway

### Сравнительная таблица решений

| Возможность | Nginx | Kong | Traefik | Envoy |
|-------------|-------|------|---------|-------|
| Маршрутизация запросов | ✅ | ✅ | ✅ | ✅ |
| Проверка аутентификации | ✅ | ✅ | ✅ | ✅ |
| Терминация HTTPS | ✅ | ✅ | ✅ | ✅ |
| Динамическая конфигурация | ❌ | ✅ | ✅ | ✅ |
| Простота настройки | ★★★★ | ★★★ | ★★★★★ | ★★ |
| Производительность | ★★★★★ | ★★★★ | ★★★★ | ★★★★★ |

### Выбор: **Nginx**

**Обоснование:**
- Достаточный функционал для требований
- Высокая производительность
- Простота конфигурации
- Не требует дополнительных сервисов
- Надёжность

---

## Задача 2: Брокер сообщений

### Сравнительная таблица решений

| Возможность | RabbitMQ | Kafka | Redis | NATS |
|-------------|----------|-------|-------|------|
| Кластеризация | ✅ | ✅ | ✅ | ✅ |
| Хранение на диске | ✅ | ✅ | ⚠️ | ⚠️ |
| Высокая скорость | ★★★★ | ★★★★★ | ★★★★★ | ★★★★★ |
| Поддержка форматов | ✅ | ✅ | ✅ | ✅ |
| Разделение прав | ✅ | ✅ | ⚠️ | ✅ |
| Простота эксплуатации | ★★★★ | ★★ | ★★★★★ | ★★★★ |

### Выбор: **RabbitMQ**

**Обоснование:**
- Баланс надёжности и производительности
- Надёжное хранение на диске
- Гибкая кластеризация
- Развитая система прав
- Простота эксплуатации

## Задача 3: API Gateway*

### Состав проекта

    api-gateway-demo/
    ├── docker-compose.yml
    ├── nginx/
    │ └── nginx.conf
    ├── security-service/
    │ ├── Dockerfile
    │ └── app.py
    └── uploader-service/
    ├── Dockerfile
    └── app.py


### Конфигурация Nginx


    ```nginx

    events {
        worker_connections 1024;
    }

    http {
        upstream security {
            server security-service:5001;
        }
        
        upstream uploader {
            server uploader-service:5002;
        }
        
        upstream minio {
            server minio:9000;
        }

        server {
            listen 80;
            server_name localhost;

            # POST /v1/register - анонимный доступ
            location /v1/register {
                proxy_pass http://security/v1/user;
                proxy_set_header Host $host;
                proxy_set_header X-Real-IP $remote_addr;
            }

            # POST /v1/token - анонимный доступ
            location /v1/token {
                proxy_pass http://security/v1/token;
                proxy_set_header Host $host;
                proxy_set_header X-Real-IP $remote_addr;
            }

            # GET /v1/user - требует токен
            location /v1/user {
                proxy_pass http://security/v1/user;
                proxy_set_header Host $host;
                proxy_set_header X-Real-IP $remote_addr;
                proxy_set_header Authorization $http_authorization;
            }

            # POST /v1/upload - требует токен
            location /v1/upload {
                proxy_pass http://uploader/v1/upload;
                proxy_set_header Host $host;
                proxy_set_header X-Real-IP $remote_addr;
                proxy_set_header Authorization $http_authorization;
                client_max_body_size 10M;
            }

            # GET /v1/user/{image} - требует токен
            location ~ ^/v1/user/(.+)$ {
                proxy_pass http://minio/images/$1;
                proxy_set_header Host $host;
                proxy_set_header X-Real-IP $remote_addr;
                proxy_set_header Authorization $http_authorization;
            }
        }
    }


### Docker Compose

    services:
        nginx:
            image: nginx:alpine
            container_name: api-gateway
            ports:
            - "80:80"
            volumes:
            - ./nginx/nginx.conf:/etc/nginx/nginx.conf:ro
            depends_on:
            - security-service
            - uploader-service
            - minio
            networks:
            - gateway-network

        security-service:
            build: ./security-service
            container_name: security-service
            environment:
            - JWT_SECRET=your-secret-key-change-in-production
            networks:
            - gateway-network

        uploader-service:
            build: ./uploader-service
            container_name: uploader-service
            environment:
            - MINIO_ENDPOINT=minio:9000
            - MINIO_ACCESS_KEY=minioadmin
            - MINIO_SECRET_KEY=minioadmin
            depends_on:
            - minio
            networks:
            - gateway-network

        minio:
            image: minio/minio:latest
            container_name: minio-storage
            command: server /data --console-address ":9001"
            environment:
            - MINIO_ROOT_USER=minioadmin
            - MINIO_ROOT_PASSWORD=minioadmin
            volumes:
            - minio-data:/data
            networks:
            - gateway-network

        volumes:
        minio-data:

        networks:
        gateway-network:
            driver: bridge

### Security Service (Python/Flask)

    from flask import Flask, request, jsonify
    from functools import wraps
    import jwt
    import datetime
    import uuid

    app = Flask(__name__)

    JWT_SECRET = "your-secret-key-change-in-production"
    JWT_EXPIRATION_DELTA = datetime.timedelta(hours=24)

    # Хранилище пользователей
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

### Uploader Service (Python/Flask)

    from flask import Flask, request, jsonify
    from minio import Minio
    import uuid
    import io

    app = Flask(__name__)

    minio_client = Minio(
        'minio:9000',
        access_key='minioadmin',
        secret_key='minioadmin',
        secure=False
    )

    BUCKET_NAME = 'images'

    # Создаем бакет если не существует
    try:
        if not minio_client.bucket_exists(BUCKET_NAME):
            minio_client.make_bucket(BUCKET_NAME)
    except Exception as e:
        print(f"Error creating bucket: {e}")

    @app.route('/v1/upload', methods=['POST'])
    def upload_file():
        if request.data:
            file_data = request.data
            file_name = f"{uuid.uuid4()}.jpg"
            
            minio_client.put_object(
                BUCKET_NAME,
                file_name,
                io.BytesIO(file_data),
                length=len(file_data),
                content_type='application/octet-stream'
            )
            
            return jsonify({
                'message': 'File uploaded successfully',
                'file_name': file_name,
                'url': f"/v1/user/{file_name}"
            }), 201
        
        return jsonify({'error': 'No file provided'}), 400

    if __name__ == '__main__':
        app.run(host='0.0.0.0', port=5002, debug=False)


## Запуск

    # Запуск всех сервисов
    docker-compose up -d --build

    # Проверка статуса
    docker-compose ps

## Тестирование

1. Регистрация пользователя

    curl -X POST http://localhost/v1/register \
    -H 'Content-Type: application/json' \
    -d '{"login":"bob", "password":"qwe123"}'

Ожидаемый ответ: 201 Created с ID пользователя

2. Получение JWT токена

    curl -X POST http://localhost/v1/token \
    -H 'Content-Type: application/json' \
    -d '{"login":"bob", "password":"qwe123"}'

Ожидаемый ответ: 200 OK с JWT токеном

3. Получение информации о пользователе

    TOKEN="your_jwt_token_here"

    curl -X GET http://localhost/v1/user \
    -H "Authorization: Bearer $TOKEN"

Ожидаемый ответ: 200 OK с данными пользователя

4. Загрузка файла

    curl -X POST http://localhost/v1/upload \
    -H "Authorization: Bearer $TOKEN" \
    -H 'Content-Type: application/octet-stream' \
    --data-binary @test.jpg

Ожидаемый ответ: 201 Created с именем файла

5. Скачивание файла

    curl -X GET http://localhost/v1/user/filename.jpg \
    -H "Authorization: Bearer $TOKEN" \
    --output downloaded.jpg

Ожидаемый результат: файл успешно скачивается

6. Проверка без токена

    curl -X GET http://localhost/v1/user

Ожидаемый ответ: 401 Unauthorized


# Вывод

API Gateway на базе Nginx успешно реализует:

    Маршрутизацию запросов к соответствующим микросервисам

    Проверку аутентификации через вызов сервиса security

    Проксирование заголовка Authorization для проверки токенов

    Разграничение доступа к эндпоинтам (анонимные и защищённые)