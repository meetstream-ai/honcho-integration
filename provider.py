"""Honcho v3 sessions, peers and peer-scoped message search."""

import os
from transport import http, RemoteError, ident


def write_scope(meeting, person):
    return "person:" + person if person else None


def read_scope(meeting):
    person = meeting.get("private_audience")
    return "person:" + person if person else None


class Provider:
    def __init__(self):
        port = os.environ.get("HONCHO_LOCAL_PORT")
        if port:
            if not port.isdigit() or not 1 <= int(port) <= 65535:
                raise ValueError("HONCHO_LOCAL_PORT must be a local TCP port")
            self.origin = "http://127.0.0.1:" + str(int(port))
            self.auth = "Bearer local"  # Official loopback-only, auth-disabled local deployment.
        else:
            self.origin = "https://api.honcho.dev"
            self.auth = "Bearer " + os.environ["HONCHO_API_KEY"]

    def call(self, method, path, data=None, timeout=30):
        return http(
            self.origin, self.auth, method, "/v3/workspaces" + path, data, timeout
        )[1]

    def put(self, turn):
        workspace = ident("workspace", turn["workspace"])
        path = "/" + workspace
        peer = ident(turn["workspace"], turn["audience"])
        session = ident("bot", turn["workspace"], turn["bot"])
        self.call("POST", "", {"id": workspace})
        self.call("POST", path + "/peers", {"id": peer})
        self.call("POST", path + "/sessions", {"id": session})
        meta = {k: turn[k] for k in ("source", "bot", "seconds", "speaker")}
        result = self.call(
            "POST",
            path + "/sessions/" + session + "/messages",
            {
                "messages": [
                    {
                        "peer_id": peer,
                        "content": turn["text"],
                        "metadata": meta,
                        "configuration": {"reasoning": {"enabled": False}},
                    }
                ]
            },
        )
        return result[0]["id"]

    def recover(self, turn):
        workspace = ident("workspace", turn["workspace"])
        session = ident("bot", turn["workspace"], turn["bot"])
        try:
            page = self.call(
                "POST",
                "/" + workspace + "/sessions/" + session + "/messages/list",
                {"filters": {"metadata": {"source": turn["source"]}}},
            )
        except RemoteError as e:
            if e.code == 404:
                return None
            raise
        rows = [
            r
            for r in page["items"]
            if r.get("metadata", {}).get("source") == turn["source"]
        ]
        return rows[0]["id"] if len(rows) == 1 else None

    def search(self, workspace, audience, query):
        w, p = ident("workspace", workspace), ident(workspace, audience)
        try:
            rows = self.call(
                "POST",
                "/" + w + "/peers/" + p + "/search",
                {"query": query, "limit": 6},
                3.0,
            )
        except RemoteError as e:
            if e.code == 404:
                return []
            raise
        return [
            ((r.get("metadata") or {}).get("source"), r["id"], r.get("content"))
            for r in rows
            if r.get("peer_id") == p and r.get("workspace_id") == w
        ]

    def forget(self, workspace, bot, rows):
        if rows:
            try:
                self.call(
                    "DELETE",
                    "/"
                    + ident("workspace", workspace)
                    + "/sessions/"
                    + ident("bot", workspace, bot),
                )
            except RemoteError as e:
                if e.code != 404:
                    raise
