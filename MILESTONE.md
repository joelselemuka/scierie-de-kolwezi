# 📌 Jalon de Sauvegarde — La Scierie de Kolwezi

- **Date d'enregistrement** : 27 Octobre 2026
- **Commit SHA** : `3478b0999a44661cb2e08fc28585e0dd58ca81a9` (court : `3478b09`)
- **Tag Git** : `v1.0-stable`
- **Branche de référence** : `milestone/v1.0-stable`
- **Auteur** : joeduciel <joelselemuka100@gmail.com>

---

## 🎯 État validé de l'application

1. **Tableau de bord Administrateur** :
   - Cartes KPIs contrastées et nettes en mode sombre et clair.
   - Sélecteur de période (7j / 14j / 30j) stylisé et fonctionnel.
   - Bouton d'impression de rapport officiel aligné.
   - Graphiques (donuts de répartition par catégorie, évolution journalière) avec bordures et légendes impeccables.
   - Tableaux d'activité vendeurs et dernières ventes sans scrollbars parasites.

2. **Pages Ventes et Clients** :
   - Barre de filtres unifiée `.table-filter-bar` : champ de recherche, date et menus déroulants sur une seule ligne.
   - Icône de recherche centrée à l'intérieur du champ (`left: 12px`).
   - KPIs clients en mode sombre lisibles avec valeurs contrastées.

3. **Finances & Échéances** :
   - Suppression effective des entrées et recalcul automatique du solde.
   - Infobulles d'actions réparées sans double infobulle native.
   - Menu renommé en **« Produits »**.

4. **Prêt pour le Déploiement** :
   - Fichiers `Dockerfile`, `docker-compose.yml`, `Procfile`, `entrypoint.sh` et `requirements.txt`.
   - Pages d'erreur personnalisées (`403.html`, `404.html`, `500.html`).
   - Configuration `settings.py` renforcée pour la production.

---

## 🔄 Comment revenir à cette version en cas de besoin

Si jamais vous souhaitez restaurer l'application exactement dans cet état :

```bash
# Option 1 : Revenir sur la branche de sauvegarde
git checkout milestone/v1.0-stable

# Option 2 : Revenir sur le tag officiel
git checkout v1.0-stable

# Option 3 : Réinitialiser la branche courante sur ce commit précis
git reset --hard 3478b09
```
