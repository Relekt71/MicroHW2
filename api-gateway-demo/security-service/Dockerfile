FROM python:3.9-alpine

WORKDIR /app

RUN pip install flask flask-cors pyjwt

COPY app.py .

CMD ["python", "app.py"]