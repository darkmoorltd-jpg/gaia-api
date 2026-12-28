import base64, os, unittest
from unittest.mock import patch
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
from app.services.inference_receipts import issue_receipt, verify_receipt

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        key=Ed25519PrivateKey.generate()
        raw=key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
        self.env={"GAIA_UAIA_RECEIPT_PRIVATE_KEY":base64.urlsafe_b64encode(raw).decode().rstrip("=")}
        self.result={"suggestions":[{"scientific_name":"Zea mays","score":0.91}]}
    def test_valid_receipt_binds_claims(self):
        with patch.dict(os.environ,self.env,clear=True):
            token=issue_receipt(user_id="u1",case_id="c1",evidence_id="e1",specialist_id="CropID",result=self.result)
            claims=verify_receipt(token,user_id="u1",result=self.result)
        self.assertEqual(claims["case_id"],"c1")
    def test_tampered_result_rejected(self):
        with patch.dict(os.environ,self.env,clear=True):
            token=issue_receipt(user_id="u1",case_id="c1",evidence_id="e1",specialist_id="CropID",result=self.result)
            with self.assertRaises(ValueError): verify_receipt(token,user_id="u1",result={"suggestions":[]})
    def test_exact_canonical_bytes_verify(self):
        from app.services.inference_receipts import canonical_result_json
        with patch.dict(os.environ,self.env,clear=True):
            canonical=canonical_result_json(self.result)
            token=issue_receipt(user_id="u1",case_id="c1",evidence_id="e1",specialist_id="CropID",result=self.result)
            claims=verify_receipt(token,user_id="u1",result=canonical)
        self.assertEqual(claims["sub"],"u1")
    def test_wrong_user_rejected(self):
        with patch.dict(os.environ,self.env,clear=True):
            token=issue_receipt(user_id="u1",case_id="c1",evidence_id="e1",specialist_id="CropID",result=self.result)
            with self.assertRaises(ValueError): verify_receipt(token,user_id="u2",result=self.result)
if __name__=="__main__": unittest.main()
