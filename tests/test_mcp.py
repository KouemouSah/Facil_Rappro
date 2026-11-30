"""v2 : les outils MCP ne doivent JAMAIS exposer de données métier au modèle."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from facil_rappro import mcp_serveur

FIX = Path(__file__).parent / "fixtures"
INTERDITS = ["ALPHA", "BETA", "GAMMA", "DELTA", "CNSS", "SALAIRES", "52110000", "00012345678",
             "1850000", "1 850 000", "640000", "5250000", "INCONNU"]


def test_outils_sans_fuite_de_donnees(tmp_path, monkeypatch):
    monkeypatch.setenv("FACIL_RAPPRO_ESPACE", str(tmp_path / "esp"))
    monkeypatch.setattr(mcp_serveur, "_espace", None)
    init = mcp_serveur.initialiser()
    racine = Path(init["racine"])
    shutil.copy(FIX / "demo_releve_banque.csv", racine / "1_A_TRAITER/RELEVES_BANQUE")
    shutil.copy(FIX / "demo_grand_livre.xlsx", racine / "1_A_TRAITER/EXTRAITS_COMPTABLES")
    st = mcp_serveur.statut()
    assert st["fichiers_releves_banque"] == 1 and st["fichiers_extraits_comptables"] == 1
    res = mcp_serveur.lancer()
    assert len(res["rapprochements"]) == 1
    r = res["rapprochements"][0]
    assert r["equilibre"] == "equilibre" and r["correspondances"] == 7
    v = mcp_serveur.verifier(r["session"])
    texte = json.dumps([st, res, v], ensure_ascii=False).upper()
    for mot in INTERDITS:
        assert mot not in texte, f"fuite de donnée : {mot}"
