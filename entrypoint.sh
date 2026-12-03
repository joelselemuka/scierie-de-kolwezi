#!/bin/sh
set -e

echo "==> Application des migrations de base de données..."
python manage.py migrate --noinput

echo "==> Collecte des fichiers statiques..."
python manage.py collectstatic --noinput

if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    echo "==> Vérification / création du superutilisateur initial..."
    python manage.py shell -c "
import os
from django.contrib.auth import get_user_model
User = get_user_model()
u = os.environ['DJANGO_SUPERUSER_USERNAME']
p = os.environ['DJANGO_SUPERUSER_PASSWORD']
e = os.environ.get('DJANGO_SUPERUSER_EMAIL', '')
if not User.objects.filter(username=u).exists():
    User.objects.create_superuser(username=u, email=e, password=p, role='admin')
    print('Superutilisateur cree:', u)
else:
    print('Superutilisateur deja existant:', u)
"
fi

echo "==> Démarrage du serveur Daphne (ASGI / WebSockets)..."
exec daphne -b 0.0.0.0 -p "${PORT:-8000}" sciellerie.asgi:application
