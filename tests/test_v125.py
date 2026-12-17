"""1.2.5 : dates déduites, confirmation en lot, chaînage des périodes, choix de l'exemplaire, nouveautés,
tableau de bord robuste (données fictives)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from facil_rappro.importers.disposition import reconstituer_date
from facil_rappro.modeles import Ligne, Releve, en_json
from facil_rappro.moteur import (
    Compte,
    Parametres,
    changer_exemplaire,
    confirmer_lignes,
    controles,
    etat,
    nouvelle_session,
    rattacher_precedent,
)

from .test_api import _analyser, client  # noqa: F401  (fixture)


@pytest.mark.parametrize("fragment, valeur, attendu", [
    ("6/08/2026", date(2026, 8, 25), date(2026, 8, 26)),  # 6, 16 ou 26 août : le 26 est le plus proche
    ("1/10/2026", date(2026, 9, 29), date(2026, 10, 1)),
    ("5/10/2026", date(2026, 10, 6), date(2026, 10, 5)),
    ("/10/2026", date(2026, 10, 15), date(2026, 10, 15)),  # aucun chiffre du jour : date de valeur
    ("9/02/2026", date(2026, 6, 30), date(2026, 6, 30)),  # trop loin de la valeur : on ne devine pas
])
def test_date_reconstituee_depuis_le_chiffre_des_unites(fragment, valeur, attendu):
    assert reconstituer_date(fragment, valeur) == attendu


def test_date_deduite_n_est_pas_a_verifier():
    ligne = Ligne("B1", "banque", date(2026, 8, 26), "FRAIS", debit=Decimal(10),
                  alertes=["date d'opération reconstituée (rognée au scan)"])
    assert ligne.date_deduite and not ligne.a_verifier
    ligne.alertes.append("montant corrigé par le solde courant (lu : 100)")
    assert ligne.a_verifier
    assert en_json(ligne)["a_verifier"] is True and en_json(ligne)["date_deduite"] is True


def _session(compta_lignes=None, debut=date(2026, 9, 1)):
    b = Releve(cote="banque", fichier="b.csv", solde_ouverture=Decimal(1000), solde_cloture=Decimal(700),
               debut=debut, fin=date(2026, 9, 30))
    b.lignes = [Ligne("B1", "banque", date(2026, 9, 3), "VIREMENT ALPHA", debit=Decimal(300),
                      alertes=["date d'opération rognée au scan : date de valeur retenue"]),
                Ligne("B2", "banque", date(2026, 9, 9), "FRAIS", debit=Decimal(10),
                      alertes=["solde corrigé (lu : 1)"])]
    b.solde_cloture = Decimal(690)
    c = Releve(cote="compta", fichier="c.xlsx", solde_ouverture=Decimal(1000), solde_cloture=Decimal(700))
    c.lignes = compta_lignes or [Ligne("C1", "compta", date(2026, 9, 2), "Fournisseur alpha", credit=Decimal(300))]
    return nouvelle_session(Compte(id="cpt1", compte_comptable="5210"), b, c, Parametres())


def test_c3c_ne_compte_que_les_montants_incertains_et_confirmation_en_lot():
    s, p = _session(), Parametres()
    c3c = next(c for c in controles(s, p) if c["code"] == "C3c")
    assert c3c["statut"] == "alerte" and c3c["message"].startswith("1 ligne")  # B2 seulement, pas la date déduite
    assert confirmer_lignes(s, ["B2", "B1", "inconnue"]) == 2
    assert s.journal[-1]["action"] == "lignes confirmées" and s.journal[-1]["lignes"] == ["B2", "B1"]
    assert not [c for c in controles(s, p) if c["code"] == "C3c" and c["statut"] == "alerte"]


def test_rapprochement_suivant_rattache_au_precedent_valide():
    """Validé après coup, le rapprochement précédent est repris par le brouillon suivant déjà ouvert."""
    s, p = _session(), Parametres()
    report = {"fin": "2026-08-31", "solde_banque": "1000", "solde_compta": "1000",
              "suspens_banque": [], "suspens_compta": [en_json(Ligne("C9", "compta", date(2026, 8, 30), "Chèque 12",
                                                                      credit=Decimal(50)))]}
    rattacher_precedent(s, report, p)
    assert s.precedent == report and any(x.id == "RC1" for x in s.compta.lignes)
    assert s.journal[-1]["action"] == "rapprochement précédent validé repris"
    rattacher_precedent(s, report, p)  # idempotent : pas de doublon de suspens
    assert [x.id for x in s.compta.lignes].count("RC1") == 1


def test_choisir_une_autre_version_du_grand_livre():
    s, p = _session(), Parametres()
    v1 = [en_json(Ligne("C1", "compta", date(2026, 9, 2), "Fournisseur alpha", credit=Decimal(300)))]
    v2 = v1 + [en_json(Ligne("C2", "compta", date(2026, 9, 30), "Agios+frais", credit=Decimal(10)))]
    s.compta.exemplaires = [{"pages": [3], "lignes": v1, "ouverture": 1000, "cloture": 700},
                            {"pages": [6], "lignes": v2, "ouverture": 1000, "cloture": 690}]
    s.compta.exemplaire_retenu = 0
    changer_exemplaire(s, "compta", 1, p)
    assert [x.id for x in s.compta.lignes if not x.id.startswith("R")] == ["C1", "C2"]
    assert s.compta.solde_cloture == 690 and s.compta.exemplaire_retenu == 1
    assert any(j["action"] == "exemplaire changé" and j["apres"] == "p.6" for j in s.journal)
    assert etat(s, p)["statut"] in ("equilibre", "arrondi", "ecart")
    with pytest.raises(ValueError):
        changer_exemplaire(s, "compta", 5, p)


def test_version_sans_solde_de_cloture_imprime_le_recalcule():
    """Grand livre sans solde de clôture imprimé : il était perdu au changement de version (écart faux)."""
    s, p = _session(), Parametres()
    v1 = [en_json(Ligne("C1", "compta", date(2026, 9, 2), "Fournisseur alpha", credit=Decimal(300),
                        solde=Decimal(700)))]
    s.compta.exemplaires = [{"pages": [3], "lignes": v1, "ouverture": 1000, "cloture": None},
                            {"pages": [6], "lignes": v1, "ouverture": 1000, "cloture": None}]
    changer_exemplaire(s, "compta", 1, p)
    assert s.compta.solde_cloture == 700


# ── API ─────────────────────────────────────────────────────────────────────
def test_tableau_de_bord_ignore_un_fichier_disparu(client, monkeypatch):  # noqa: F811
    c, _ = client

    def disparu(chemin):
        raise FileNotFoundError(chemin)

    monkeypatch.setattr("facil_rappro.importers.empreinte", disparu)
    r = c.get("/api/etat")
    assert r.status_code == 200 and r.json()["fichiers"] == []


def test_api_confirmation_en_lot_et_nouveautes(client, monkeypatch):  # noqa: F811
    c, _ = client
    sid = _analyser(c)["resultat"]["sessions"][0]
    ids = [x["id"] for x in c.get(f"/api/sessions/{sid}").json()["session"]["banque"]["lignes"][:2]]
    r = c.post(f"/api/sessions/{sid}/lignes/confirmer", json={"ids": ids})
    assert r.status_code == 200
    assert all(x["verifiee"] for x in r.json()["session"]["banque"]["lignes"][:2])
    from facil_rappro import __version__, nouveautes

    monkeypatch.setitem(nouveautes.NOUVEAUTES, __version__, ["Nouveauté fictive"])
    n = c.get("/api/nouveautes").json()
    assert n["points"] == ["Nouveauté fictive"] and not n["deja_vues"]
    c.post("/api/nouveautes/vues")
    assert c.get("/api/nouveautes").json()["deja_vues"]
    assert c.post(f"/api/sessions/{sid}/exemplaire", json={"cote": "compta", "index": 3}).status_code == 400


def test_valider_une_periode_met_a_jour_le_brouillon_suivant(client):  # noqa: F811
    """Le brouillon d'octobre existe déjà quand septembre est validé : il reprend soldes et suspens."""
    import copy

    c, esp = client
    sid = _analyser(c)["resultat"]["sessions"][0]
    d = esp.stockage.session(sid)
    suivant = copy.deepcopy(d)
    suivant.update({"id": "suivant01", "debut": "2026-10-01", "fin": "2026-10-31", "fichiers": []})
    suivant["banque"]["fichier"] = suivant["compta"]["fichier"] = "autre.pdf"  # pas les mêmes pièces
    esp.stockage.enregistrer_session(suivant)
    r = c.post(f"/api/sessions/{sid}/valider", json={"utilisateur": "Test", "forcer": True}).json()
    assert r["chaines"] == ["suivant01"]
    v = c.get("/api/sessions/suivant01").json()
    assert v["session"]["precedent"]["fin"].startswith("2026-09-30")
    assert any(j["action"] == "rapprochement précédent validé repris" for j in v["session"]["journal"])
    assert any(x["id"].startswith("RC") for x in v["session"]["compta"]["lignes"])  # suspens reportés
