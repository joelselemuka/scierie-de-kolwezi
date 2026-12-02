# scierie-de-kolwezi

Application web de gestion pour **La Scierie de Kolwezi** développée avec Django, HTMX, Channels et WhiteNoise.

## Technologies principales

- **Backend** : Django 5.2, Daphne (ASGI), Django Channels, Django HTMX
- **Base de données** : SQLite (développement) / PostgreSQL (production via `dj-database-url`)
- **Temps réel & Cache** : Redis (`channels-redis`, `django-redis`) avec repli automatique en mémoire locale
- **Documents & PDF** : WeasyPrint, ReportLab, Pillow
- **Fichiers statiques** : WhiteNoise

## Installation rapide (développement)

```bash
python -m venv venv
# Windows : venv\Scripts\activate
# Linux/macOS : source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

## Déploiement

Consulter [DEPLOYMENT.md](DEPLOYMENT.md) pour la configuration en production (variables d'environnement, Docker Compose, Render/Procfile, Linux/Nginx).
