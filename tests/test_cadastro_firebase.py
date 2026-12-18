import base64
import json
import os
from unittest.mock import patch

from config import firebase_config as firebase, settings
from tests.test_app import Base


class CadastroFirebase(Base):
    def test_formatos(self):
        dados = {"project_id": "demo", "private_key": "linha1\nlinha2"}
        bruto = json.dumps(dados)
        for valor in (bruto, "'" + bruto + "'", '"'+bruto+'"', json.dumps(bruto),
                      "FIREBASE_CREDENTIALS_JSON='" + bruto + "'",
                      bruto.replace("\\n", "\\\\n"), bruto.replace("\\n", "\n"),
                      base64.b64encode(bruto.encode()).decode()):
            self.assertEqual(firebase._decodificar(valor), dados)

    def test_get_consulta_bootstrap(self):
        with patch.object(settings, "ADMIN_SETUP_TOKEN", "teste"):
            c = self.app.test_client()
            r = c.get("/register")
            self.assertEqual(r.status_code, 200)
            self.assertIn('name="setup_token"', r.text)
            self.db.collection("config").document("bootstrap").set({"admin_inicial": "teste"})
            r = c.get("/register")
            self.assertEqual(r.status_code, 200)
            self.assertNotIn('name="setup_token"', r.text)

    def test_erro_nao_vaza_valor(self):
        firebase.set_db(None)
        self.addCleanup(firebase.set_db, self.db)
        with patch.object(settings, "ADMIN_SETUP_TOKEN", "teste"), patch.object(
                settings, "EM_VERCEL", True), patch("firebase_admin.get_app", side_effect=ValueError):
            for valor in ("x"*2177, "{conteudo_interno", "", '{"project_id":"teste"}'):
                with patch.dict(os.environ, {"FIREBASE_CREDENTIALS_JSON": valor}), \
                        self.assertLogs(self.app.logger, level="ERROR") as logs:
                    r = self.app.test_client().get("/register")
                    self.assertEqual(r.status_code, 503)
                    if valor:
                        self.assertNotIn(valor, r.text + str(logs.output))
