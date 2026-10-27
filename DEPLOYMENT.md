# Guide de Déploiement en Production — La Scierie

Ce document détaille toutes les étapes pour déployer l'application **La Scierie** de manière sécurisée, performante et 100% opérationnelle en environnement de production.

---

## 1. Prérequis & Checklist de Sécurité

Avant toute mise en ligne :
- [x] **Clé secrète** : Définir une variable d'environnement `SECRET_KEY` unique et aléatoire d'au moins 50 caractères.
- [x] **Mode DEBUG** : Vérifier que `DEBUG=False` est bien actif en production.
- [x] **Domaines autorisés** : Spécifier `ALLOWED_HOSTS` avec vos noms de domaine réels.
- [x] **Origines CSRF** : Renseigner `CSRF_TRUSTED_ORIGINS` avec vos URLs en `https://`.
- [x] **Fichiers statiques** : Gérés automatiquement via **WhiteNoise** avec compression intégrée.
- [x] **Pages d'erreurs personnalisées** : `404.html`, `500.html` et `403.html` sont incluses et harmonisées avec la charte graphique.
- [x] **Base de données** : Prise en charge automatique de PostgreSQL ou MySQL via `DATABASE_URL` (SQLite par défaut si non renseigné).

---

## 2. Variables d'Environnement (`.env`)

Copiez le modèle `.env.example` en `.env` :

```bash
cp .env.example .env
```

| Variable | Description | Exemple en Production |
|---|---|---|
| `SECRET_KEY` | Clé secrète cryptographique Django | `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DEBUG` | Mode débogage (doit être `False`) | `False` |
| `ALLOWED_HOSTS` | Domaines autorisés (séparés par virgule) | `scierie.monentreprise.com,192.168.1.100` |
| `CSRF_TRUSTED_ORIGINS` | Origines autorisées pour requêtes POST HTTPS | `https://scierie.monentreprise.com` |
| `DATABASE_URL` | Chaîne de connexion à la base de données | `postgres://user:password@host:5432/scierie_db` |
| `REDIS_URL` | Serveur Redis (pour WebSockets & cache) | `redis://127.0.0.1:6379/1` (optionnel) |
| `SECURE_SSL_REDIRECT` | Rediriger tout le trafic HTTP vers HTTPS | `True` (si certificat SSL actif) |
| `SESSION_COOKIE_SECURE` | Cookies de session réservés à HTTPS | `True` (si HTTPS) |
| `CSRF_COOKIE_SECURE` | Cookies CSRF réservés à HTTPS | `True` (si HTTPS) |
| `TIME_ZONE` | Fuseau horaire de l'établissement | `Africa/Douala` |

---

## 3. Option A : Déploiement Cloud (Render, Railway, Heroku, etc.)

Le projet contient un `Procfile` prêt à l'emploi.

### Sur Render.com :
1. Créez un nouveau **Web Service** connecté à votre dépôt Git.
2. Choisissez l'environnement **Python 3**.
3. **Build Command** :
   ```bash
   pip install --upgrade pip && pip install -r requirements.txt && python manage.py collectstatic --noinput
   ```
4. **Start Command** :
   ```bash
   daphne -b 0.0.0.0 -p $PORT sciellerie.asgi:application
   ```
5. Ajoutez les variables d'environnement dans l'onglet **Environment** (`SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `DATABASE_URL`).
6. Ajoutez un service **PostgreSQL** géré par Render (injecte automatiquement `DATABASE_URL`).

---

## 4. Option B : Déploiement avec Docker & Docker Compose (Recommandé pour VPS)

Le projet contient un `Dockerfile` optimisé (avec toutes les dépendances graphiques pour WeasyPrint/PDF) et un `docker-compose.yml` multi-services (PostgreSQL 16 + Redis 7 + Django/Daphne).

### Lancement en une commande :
```bash
docker compose up -d --build
```

### Création du compte administrateur :
```bash
docker compose exec web python manage.py createsuperuser
```

### Vérification des conteneurs :
```bash
docker compose ps
docker compose logs -f web
```

---

## 5. Option C : Déploiement direct sur serveur Linux (Ubuntu / Debian)

### 1. Installation des paquets système :
```bash
sudo apt update && sudo apt install -y python3-venv python3-pip libpq-dev \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz0b libopenjp2-7 libjpeg-dev nginx
```

### 2. Cloner et préparer l'environnement virtuel :
```bash
cd /var/www
git clone <votre-depot> scierie
cd scierie
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
nano .env  # Renseignez vos valeurs
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
```

### 3. Service Systemd pour Daphne (`/etc/systemd/system/scierie.service`) :
```ini
[Unit]
Description=Daphne ASGI Server pour La Scierie
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/var/www/scierie
EnvironmentFile=/var/www/scierie/.env
ExecStart=/var/www/scierie/venv/bin/daphne -b 127.0.0.1 -p 8000 sciellerie.asgi:application
Restart=always

[Install]
WantedBy=multi-user.target
```

Activez le service :
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now scierie.service
```

### 4. Configuration Nginx (`/etc/nginx/sites-available/scierie`) :
```nginx
server {
    listen 80;
    server_name scierie.monentreprise.com;

    client_max_body_size 20M;

    # Fichiers médias
    location /media/ {
        alias /var/www/scierie/media/;
    }

    # Proxy HTTP & WebSockets
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```
Activez le site et appliquez le certificat SSL avec Certbot :
```bash
sudo ln -s /etc/nginx/sites-available/scierie /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d scierie.monentreprise.com
```

---

## 6. Commandes d'exploitation utiles

* **Appliquer les futures migrations :**
  ```bash
  python manage.py migrate --noinput
  ```
* **Recompiler les fichiers statiques :**
  ```bash
  python manage.py collectstatic --noinput
  ```
* **Sauvegarder la base de données SQLite :**
  ```bash
  cp db.sqlite3 backups/db_$(date +%Y%m%d_%H%M%S).sqlite3
  ```
* **Sauvegarder PostgreSQL :**
  ```bash
  pg_dump -U scierie_user scierie_db > backups/dump_$(date +%Y%m%d_%H%M%S).sql
  ```
