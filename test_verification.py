from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from app import app
from database import connect, initialize

class ProviderFlowTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        config=dict(app.config)
        self.addCleanup(app.config.update,config)
        self.db=Path(self.tmp.name)/"test.sqlite3"
        initialize(self.db)
        app.config.update(DATABASE=self.db,VERIFICATION_MODE="live",TWILIO_ACCOUNT_SID="AC"+"a"*32,
                          TWILIO_AUTH_TOKEN="test",TWILIO_VERIFY_SERVICE_SID="VA"+"1"*32,BULKPE_API_KEY="test")
        self.client=app.test_client()
        self.phone="9876543210"
        self.pan="ABCDE1234F"
        self.sid="VE"+"b"*32
        http=patch("verification.requests.post")
        self.post=http.start()
        self.addCleanup(http.stop)

    def response(self, data, status=200):
        self.post.return_value=Mock(status_code=status,json=Mock(return_value=data))

    def send(self):
        self.response({"status":"pending","sid":self.sid},201)
        self.assertTrue(self.client.post("/step/1",data={"action":"phone","phone":self.phone}).location.endswith("/step/1"))

    def check(self):
        self.response({"status":"approved","sid":self.sid,"to":"+91"+self.phone})
        self.assertTrue(self.client.post("/step/1",data={"otp":"234567"}).location.endswith("/step/2"))

    def test_provider_contract_and_consent_gate(self):
        self.send()
        self.assertEqual(self.post.call_args.kwargs["data"],{"To":"+91"+self.phone,"Channel":"sms"})
        self.assertNotIn(b"123456",self.client.get("/step/1").data)
        self.response({"status":"pending"})
        self.assertEqual(self.client.post("/step/1",data={"otp":"123456"}).status_code,400)
        self.assertTrue(self.client.get("/step/3").location.endswith("/step/1"))
        self.check()
        self.assertEqual(self.post.call_args.kwargs["data"],{"VerificationSid":self.sid,"Code":"234567"})
        for data in ({"isPanValid":False,"pan":self.pan},{"isPanValid":True,"pan":"OTHER1234F"},{}):
            self.response({"status":True,"statusCode":200,"data":data})
            self.assertEqual(self.client.post("/step/2",data={"pan":self.pan}).status_code,400)
            self.assertTrue(self.client.get("/step/3").location.endswith("/step/2"))
        self.response({"status":True,"statusCode":200,"data":{"pan":self.pan,"isPanValid":True,"name":"Test Worker","dob":"ignored"}})
        r=self.client.post("/step/2",data={"pan":self.pan.lower()},follow_redirects=True)
        self.assertEqual(r.request.path,"/step/3")
        self.assertIn(b"Test Worker",r.data)
        self.assertEqual(self.post.call_args.args[0],"https://api.bulkpe.in/client/verifyPan")
        self.assertEqual(self.post.call_args.kwargs["json"],{"pan":self.pan})
        self.assertIn("Authorization",self.post.call_args.kwargs["headers"])
        with closing(connect(self.db)) as db:
            receipt=db.execute("SELECT * FROM identity_checks WHERE holder='Test Worker'").fetchone()
            self.assertEqual(receipt["pan_suffix"],self.pan[-4:])
            self.assertNotIn(self.pan,tuple(receipt))
        self.client.post("/step/3",data={"agree":"yes"})
        self.assertTrue(self.client.get("/step/6").location.endswith("/step/4"))
        self.assertEqual(self.client.post("/step/4",follow_redirects=True).status_code,200)

    def test_missing_config_never_enables_fixed_code(self):
        app.config["TWILIO_AUTH_TOKEN"]=""
        self.assertEqual(self.client.post("/step/1",data={"action":"phone","phone":self.phone}).status_code,503)
        self.assertEqual(self.client.post("/step/1",data={"otp":"123456"}).status_code,400)
        self.post.assert_not_called()

    def test_expired_code_and_throttling(self):
        self.send()
        self.assertEqual(self.client.post("/step/1",data={"action":"phone","phone":self.phone}).status_code,429)
        self.response({},404)
        self.assertEqual(self.client.post("/step/1",data={"otp":"123456"}).status_code,400)
        self.assertTrue(self.client.get("/step/2").location.endswith("/step/1"))

