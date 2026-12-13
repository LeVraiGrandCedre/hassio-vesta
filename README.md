# eeproperty / Vesta pour Home Assistant

Intégration **non officielle et en lecture seule** du portail eeproperty et de la buanderie Vesta.

Elle utilise l'API mobile privée découverte dans l'application Android eeproperty. Cette API n'est ni documentée ni garantie : elle peut changer sans préavis.

## Fonctions

- Solde du compte en CHF.
- Une entité par machine :
  - `libre` : machine disponible ;
  - `vous` : votre cycle est en cours ;
  - `autre` : machine occupée par un autre résident ;
  - `indisponible` ou `erreur`.
- Dernier cycle : date, machine, durée, coût et solde restant.
- Coût et nombre de cycles du mois courant.
- Événements Home Assistant :
  - `eeproperty_machine_finished` : votre cycle vient de se terminer ;
  - `eeproperty_machine_available` : une machine occupée par un autre résident vient de se libérer.

Aucune action sur les machines, les réservations ou les paiements n'est effectuée.

## Installation

Home Assistant 2024.11 ou plus récent.

### Avec HACS (recommandé)

[![Ouvrir dans HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=LeVraiGrandCedre&repository=hassio-vesta&category=integration)

1. Dans HACS, menu **⋮ → Dépôts personnalisés**, ajouter `https://github.com/LeVraiGrandCedre/hassio-vesta` avec le type **Intégration** (ou utiliser le bouton ci-dessus).
2. Télécharger **eeproperty / Vesta**, puis redémarrer Home Assistant.
3. Aller dans **Paramètres → Appareils et services → Ajouter une intégration → eeproperty**.
4. Saisir le code immeuble et le code personnel.

### À la main

1. Copier `custom_components/eeproperty` dans `/config/custom_components/`.
2. Redémarrer Home Assistant.
3. Poursuivre comme aux étapes 3 et 4 ci-dessus.

Les identifiants sont enregistrés dans l'entrée de configuration Home Assistant. Ils ne doivent jamais être ajoutés au dépôt. Si le code personnel change, Home Assistant propose de le saisir à nouveau.

> Si le compte exige une authentification à deux facteurs par SMS, la connexion automatique n'est actuellement pas prise en charge.

## Exemples d'automatisations

### Votre cycle est terminé

```yaml
triggers:
  - trigger: event
    event_type: eeproperty_machine_finished
actions:
  - action: notify.mobile_app_votre_iphone
    data:
      title: Buanderie
      message: "{{ trigger.event.data.machine }} a terminé son cycle."
```

### Une machine devient disponible

```yaml
triggers:
  - trigger: event
    event_type: eeproperty_machine_available
conditions:
  - condition: time
    after: "07:00:00"
    before: "22:00:00"
actions:
  - action: notify.mobile_app_votre_iphone
    data:
      title: Buanderie
      message: "{{ trigger.event.data.machine }} est maintenant libre."
```

### Solde faible

Remplacer l'entité par celle de votre installation :

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.eeproperty_solde
    below: 5
actions:
  - action: notify.mobile_app_votre_iphone
    data:
      title: eeproperty
      message: "Votre solde est inférieur à 5 CHF. Pensez à le recharger dans l'application officielle."
      data:
        url: https://login.eeproperty.com
```

## Développement

```bash
python -m pip install -r requirements-dev.txt
pytest -q
```

Les tests unitaires ne contactent pas l'API et ne nécessitent pas d'identifiants.

Pour tester l'API réelle en lecture seule, copier `.env.example` en `.env`, y renseigner le code immeuble et le code personnel, puis lancer `python probe.py`. Le script n'affiche ni identifiants, ni token.

## Sécurité et limites

- Aucun paiement n'est initié par cette intégration.
- Aucun secret, token ou fichier `.env` ne doit être commité.
- Le polling a lieu toutes les 60 secondes ; chaque passage lit le compte, les machines et les 100 dernières utilisations, soit trois requêtes GET.
- Projet indépendant, sans affiliation avec eeproperty SA.

## Tests

Les tests se lancent localement avec `pytest -q`. Les workflows GitHub Actions lancent `ruff`, `pytest`, la validation HACS et `hassfest` à chaque push.

## Licence

[MIT](LICENSE).
