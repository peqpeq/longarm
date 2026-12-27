"""The service over real HTTP on localhost: who is let in and what needs a signature."""
import base64, json, socket, subprocess, tempfile, threading, unittest, urllib.error, urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from longarm.core import config
from longarm.network import approval, devices, net, security
from longarm.server.app import Handler
from longarm.system import pad


def openssl(*args, **more):
    return subprocess.run(["openssl", *args], capture_output=True, check=True, **more).stdout


class Service(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config.save({"id": "desktop", "name": "Desktop"})
        cls.patches = [mock.patch.object(net, "identify", lambda token: {"id": "phone", "kind": "phone"} if token == "good" else None),
                       mock.patch.object(devices, "seen", lambda member: None),
                       mock.patch.object(security, "run", lambda *a: ""),
                       mock.patch.object(Handler, "log_message", lambda *a: None)]
        for patch in cls.patches:
            patch.start()
        cls.web = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.web.serve_forever, daemon=True).start()
        cls.folder = tempfile.TemporaryDirectory()
        cls.key = Path(cls.folder.name) / "phone.pem"
        openssl("ecparam", "-name", "prime256v1", "-genkey", "-noout", "-out", str(cls.key))
        public = openssl("pkey", "-in", str(cls.key), "-pubout", "-outform", "DER")
        cls.call("/enroll", {"key": base64.b64encode(public).decode()})

    @classmethod
    def tearDownClass(cls):
        cls.web.shutdown()
        cls.web.server_close()
        cls.folder.cleanup()
        for patch in cls.patches:
            patch.stop()

    @classmethod
    def call(cls, path, body=None, token="good"):
        request = urllib.request.Request(f"http://127.0.0.1:{cls.web.server_port}{path}",
                                         None if body is None else json.dumps(body).encode(),
                                         {"Authorization": "Bearer " + token, "X-Language": "en"})
        try:
            with urllib.request.urlopen(request, timeout=10) as reply:
                return reply.status, json.load(reply)
        except urllib.error.HTTPError as error:
            with error:
                return error.code, json.load(error)

    def signature(self, purpose):
        nonce = self.call("/challenge")[1]["nonce"]
        signed = openssl("dgst", "-sha256", "-sign", str(self.key), input=f"{purpose}|desktop|{nonce}".encode())
        return {"nonce": nonce, "sig": base64.b64encode(signed).decode()}

    def test_a_stranger_gets_nothing(self):
        self.assertEqual(self.call("/chats", token="wrong")[0], 403)

    def test_unknown_path(self):
        self.assertEqual(self.call("/nothing")[0], 404)
        self.assertEqual(self.call("/nothing", {})[0], 404)

    def test_a_switched_off_feature_is_refused(self):
        config.save({"id": "desktop", "name": "Desktop", "allow": {"files": False}})
        try:
            self.assertEqual(self.call("/outbox")[0], 403)
        finally:
            config.save({"id": "desktop", "name": "Desktop"})

    def test_searching_files_needs_a_fingerprint(self):
        self.assertEqual(self.call("/find?q=report")[0], 403)
        self.assertEqual(self.call("/files-access", self.signature("control"))[0], 403)
        self.assertIn("grant", self.call("/files-access", self.signature("files"))[1])

    def test_dangerous_request_runs_only_once_confirmed(self):
        held = approval.hold("phone", "delete it", "desktop", "chat")
        self.assertEqual(self.call("/ask", {"approved": held})[0], 403)
        self.assertEqual(self.call(f"/approve?id={held}", self.signature("unlock"))[0], 403)
        self.assertEqual(self.call(f"/approve?id={held}", self.signature("danger"))[0], 200)
        self.assertEqual(approval.take("phone", held)["text"], "delete it")
        self.assertRaises(PermissionError, approval.take, "phone", held)

    def test_touchpad_lines_go_to_the_helper_while_the_grant_is_open(self):
        sent = []
        with mock.patch.object(pad, "send", sent.append):
            # as the phone does it: no length, a line per command until the connection is closed
            with socket.create_connection(("127.0.0.1", self.web.server_port), timeout=10) as phone:
                phone.sendall(f"POST /pad-stream?g={security.INPUT.new()} HTTP/1.0\r\nAuthorization: Bearer good\r\n\r\n"
                              "click\n\nrel 1.0 2.0\n".encode())
                phone.shutdown(socket.SHUT_WR)
                self.assertIn(b"200", phone.recv(200).split(b"\r\n")[0])
        self.assertEqual(sent, ["click", "rel 1.0 2.0"])


if __name__ == "__main__":
    unittest.main()
