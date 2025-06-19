FROM python:3.9
WORKDIR /app
COPY app.py .
RUN pip install flask redis
EXPOSE 8080
CMD ["python", "app.py"]
