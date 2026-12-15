<details>

<summary> ⏳ Critère 15.1 - Corrections liées à l'input de vidéo</summary>

**RAWeb/RGAA** : [Critère X.X](https://accessibilite.public.lu/fr/raweb1.1/criteres.html#crit-15-1)
**Ticket** : [PC-XXXXX](https://passculture.atlassian.net/browse/PC-44862)  
**PR** : [#XXXX](https://github.com/pass-culture/pass-culture-main/pull/25656)

**Problème** 😱  

-> Un champ texte de 150 caractères a été ajouté pour permettre au contributeur de résumer le contenu de la vidéo. Cette information peut être suffisante pour certaines vidéos, mais ne permet pas de restituer l'intégralité de leur contenu. La possibilité de fournir une transcription textuelle complète de la vidéo reste donc nécessaire.
-> Aucune aide à la saisie ne rappelle au contributeur la nécessité de vérifier la présence et la qualité des sous-titres des vidéos publiées sur YouTube.

**Correction** 💡  

--> Ajout d'un texte demandant de bien vérifier les sous-titres youtube.
--> Utilisation d'un champ de type Markdown structurable, avec des instructions, plutôt qu’un input de texte simple.
--> Augmentation de la taille du champ de description de 150 à 3000 caractères.

**Retours audit** 🔥  
Texte

</details>

<br>
