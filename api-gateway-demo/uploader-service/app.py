from flask import Flask, request, jsonify
from minio import Minio
from minio.error import S3Error
import uuid
import io
from PIL import Image

app = Flask(__name__)

# MinIO клиент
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
        print(f"Bucket '{BUCKET_NAME}' created")
except Exception as e:
    print(f"Error creating bucket: {e}")

@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'ok'}), 200

@app.route('/v1/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files and request.data:
        # Если файл передан в теле запроса (octet/stream)
        file_data = request.data
        file_name = f"{uuid.uuid4()}.jpg"
        
        # Пробуем сжать изображение
        try:
            img = Image.open(io.BytesIO(file_data))
            # Сохраняем сжатое изображение
            output = io.BytesIO()
            img.save(output, format='JPEG', quality=85)
            compressed_data = output.getvalue()
            
            # Загружаем в MinIO
            minio_client.put_object(
                BUCKET_NAME,
                file_name,
                io.BytesIO(compressed_data),
                length=len(compressed_data),
                content_type='image/jpeg'
            )
        except Exception as e:
            # Если не изображение, загружаем как есть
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
    
    elif 'file' in request.files:
        file = request.files['file']
        file_name = f"{uuid.uuid4()}.jpg"
        
        # Обработка загруженного файла
        file_data = file.read()
        
        try:
            img = Image.open(io.BytesIO(file_data))
            output = io.BytesIO()
            img.save(output, format='JPEG', quality=85)
            compressed_data = output.getvalue()
            
            minio_client.put_object(
                BUCKET_NAME,
                file_name,
                io.BytesIO(compressed_data),
                length=len(compressed_data),
                content_type='image/jpeg'
            )
        except:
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