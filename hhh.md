c'est vraiment un travail d'amateur ce que tu as. je te rappelle que c'est une application professionnelle. je te demande aussi de te positionner comme un expert en design et expert en systeme d'information et expert en programmation web avec django.

je vais lister tous les problemes:

## espace admin

tu dois comprendre que les taches sont partagée par role ça signifie que l'admin ne peut pas créer une vente, une depenses ou une entrée,
le vendeur ne peut pas gérer les utilisateurs ou les categories etc.


### design interface

* mets les textes en UTF-8 parce que les textes avec accent s'affiche très bizzarement

* Menus: tous les menus doivent avoir le statut "actif" et mettre l'indicateur sur le menu pour expliquer que c'est ce menu qui est actif

* le tableau de bord est vraiment nul. il faut que ça soit quelque chose de très professionnel avec des graphiques et des statistiques.

* le footer doit etre encré en bas de la page


* je ne vois aucune execution des requette avec htmx par exemple pour les recherches et filtrage on doit toujours utiliser HTMX

* les tableaux doivent avoir la taille max de la section dans laquelle ils se trouvent

* utilise toujours et partous les modales pour modifier les information et pour les créations 

* utilise des icones pour les boutons d'action et une info bulle personnalisée pour le detail du bouton

### page catalogue:
* voici l'erreur qu'on me retourne:
TemplateSyntaxError at /catalogue/
'catalogue_tags' is not a registered tag library. Must be one of:
admin_list
admin_modify
admin_urls
cache
django_htmx
i18n
l10n
log
static

### pages depenses et entrées:

* supprime les bouton de creation
* ajoutes les boutons valider, annuler, supprimer et modifier une depenses dans les tableau
* ajoute des filtres de recherche par date, par statut (depenses)
* utilise toujours htmx pour les recherche et filtrage
* ajoute le bouton supprimer et modifier (tableau entrées)
* ajoute des KPIs dans la page entrées pour les types d'entrées (sciages, vente charges, locations, autres) avec le total exacte

### page Échéances récurrentes:

* ajoute le filtre par date d'échéance (mois et année) et par statut (en retard, à venir, payé)

* pour les action dans le tableau ajoute un menu (liste des menus): modifier, payer, supprimer)

* tu dois revoir ce systeme. le but est de permettre à l'admin d'etre toujours informé de la situation de l'entreprise par rapport à l'Etat (paiement de ses taxes et impots). donc il doit savoir si une taxe ou impot de l'echeance X est deja payé 
### page utilisateur:

* ajoute les menus d'action: activer, desactiver, supprimer, modifier avec les icones avant


## espace vendeur

ici c'est le bordel total. un design très très amateur

### page nouvelle vente:

* les KPIs doivent venir après le titre "Nouvelle vente"
* supprime le block avec les 3 boutons: vente, entrées et depenses
* la categorie: "dimension fixe" se repete 4 fois et "Deuxieme" 2 fois. "dimension fixe" doit etre actif en amont
* dans le dossier "icones" tu y trouveras les icones SVG à utiliser pour les categories

* utilise HTMX pour la selection et ajout des produits dans le panier

* exemple: la categorie : "dimension fixe" quand les dimension apparaissent et qu'on a fait un choix, celui-ci doit etre actif " avec couleur principale" 

* les deux blocks "categories" et zone de remplissage de quantité et prix doivent etre separée comme dans l'image. pas de fond citron dans le deuxieme block il doit etre blanc lui aussi

* ajoute les bouton Entrée et depenses en bas juste apres le 2e block.




le design actuel et le UX sont incomplets, je vais avoir une application professionnelle et attirante surtout qui repond et couvre tous les besoin du client
