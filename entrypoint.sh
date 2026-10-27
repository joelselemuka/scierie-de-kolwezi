#!/bin/sh
set -e

echo "==> Application des migrations de base de données..."
python manage.py migrate --noinput

echo "==> Collecte des fichiers statiques..."
python manage.py collectstatic --noinput

echo "==> Démarrage du serveur Daphne (ASGI / WebSockets)..."
exec daphne -b 0.0.0.0 -p "${PORT:-8000}" sciellerie.asgi:application
