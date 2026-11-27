"""
WSGI Entry point for production deployment (Gunicorn / uWSGI)
Usage:
    gunicorn wsgi:app --bind 0.0.0.0:5000 --workers 1 --threads 4
"""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run()
