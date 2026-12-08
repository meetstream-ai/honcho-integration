import os
import unittest
from unittest.mock import patch

from provider import Provider
from transport import ident

TURN = dict(
    workspace="one",
    bot="first",
    person="alice",
    audience="person:alice",
    source="id1",
    text="I prefer diagrams.",
    speaker="Alice",
    seconds=1,
)


class HonchoContract(unittest.TestCase):
    def test_message_lifecycle_under_one_workspace_and_peer(self):
        w = ident("workspace", "one")
        peer = ident("one", "person:alice")
        s = ident("bot", "one", "first")
        row = {
            "id": "msg",
            "peer_id": peer,
            "workspace_id": w,
            "session_id": s,
            "metadata": {"source": "id1"},
            "content": "I prefer diagrams.",
        }
        with patch.dict(
            os.environ, {"HONCHO_API_KEY": "demo", "HONCHO_LOCAL_PORT": ""}
        ):
            p = Provider()
        with patch.object(
            p,
            "call",
            side_effect=[
                {},
                {},
                {},
                [row],
                [row, {**row, "workspace_id": "another"}],
                {"items": [row]},
                {},
            ],
        ) as call:
            self.assertEqual(p.put(TURN), "msg")
            self.assertEqual(
                p.search("one", "person:alice", "preferences"),
                [("id1", "msg", "I prefer diagrams.")],
            )
            self.assertEqual(p.recover(TURN), "msg")
            p.forget("one", "first", [row])
            paths = [op.args[1] for op in call.call_args_list]
            self.assertEqual(
                paths,
                [
                    "",
                    "/" + w + "/peers",
                    "/" + w + "/sessions",
                    "/" + w + "/sessions/" + s + "/messages",
                    "/" + w + "/peers/" + peer + "/search",
                    "/" + w + "/sessions/" + s + "/messages/list",
                    "/" + w + "/sessions/" + s,
                ],
            )
            msg = call.call_args_list[3].args[2]["messages"][0]
            self.assertEqual(msg["peer_id"], peer)
            self.assertFalse(msg["configuration"]["reasoning"]["enabled"])
