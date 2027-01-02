"""Long random sequences of what a viewer can do. After each step the list must say exactly what a plain model says."""

import random
import re
from contextlib import closing
from html import unescape

import pytest
from test_transfer import anime, key, linked_template, mal, record, root  # noqa: F401

from anime_project import library
from anime_project.transfer import importing
from anime_project.web import create_app

TOTALS = {"Q2": 12, "Q3": 9, "Q4": None, "Q5": None, "Q7": 3, "Q8": 24, "Q9": 10}
STATUSES = {"Watching": "watching", "Completed": "completed", "On-Hold": "paused", "Dropped": "dropped"}


def hidden(text):
    return dict(re.findall(r'<input type="hidden" name="(\w+)" value="([^"]*)"', text))


def settled(state, seen, total):
    """The rules of the list, written again from the manual and not from the code."""
    if total and (seen == total and state == "watching" or state == "completed"):
        return "completed", total
    return state, seen


class Viewer:
    def __init__(self, folder, seed):
        self.root, self.random = folder, random.Random(seed)
        app = create_app(folder)
        app.testing = True
        self.client = app.test_client()
        self.model, self.undo = {}, None
        self.file, self.status, self.written, self.ours = (
            None,
            None,
            False,
            False,
        )  # what the import knows of Q8

    def form(self, sid):
        page = self.client.get(f"/anime/{key(sid)}").text
        return hidden(page.split("<h1", 1)[1])

    def post(self, sid, **values):
        before = self.model.get(sid)
        data = {**self.form(sid), **{k: str(v) for k, v in values.items()}}
        answer = self.client.post(f"/list/{key(sid)}", data=data, follow_redirects=True)
        if answer.status_code == 200:
            self.ours = self.ours and sid != "Q8"
            notice = answer.text.split('class="notice"', 1)[1].split("</form>", 1)[0]
            self.undo = (sid, before, unescape(re.search(r'action="([^"]+)"', notice)[1]), hidden(notice))
        return answer.status_code

    def plan(self, sid):
        code = self.post(sid, action="plan")
        assert code == (400 if sid in self.model else 200)
        if code == 200:
            self.model[sid] = ("planned", 0, None, None, None, 0)

    def save(self, sid):
        last = TOTALS[sid] or 14
        state, seen = (
            self.random.choice(list(library.STATES)),
            self.random.choice([0, 1, last - 1, last, last + 1]),
        )
        score, started = self.random.choice([None, 1, 85, 100]), self.random.choice([None, "2020", "2021-03"])
        shown = "" if score is None else str(score / 10)
        code = self.post(sid, action="save", state=state, seen=seen, score=shown, started=started or "",
                         finished="", rewatches=2)  # fmt: skip
        total = TOTALS[sid]
        bad = total and seen > total or state == "planned" and seen
        assert code == (400 if bad else 200)
        if not bad:
            self.model[sid] = (*settled(state, seen, total), score, started, None, 2)

    def advance(self, sid):
        state, seen, *rest = self.model.get(sid, (None, 0))
        code = self.post(sid, action="advance")
        total = TOTALS[sid]
        bad = state is None or state == "completed" or total and seen >= total
        assert code == (400 if bad else 200)
        if not bad:
            self.model[sid] = (*settled("watching", seen + 1, total), *rest)

    def remove(self, sid):
        code = self.post(sid, action="remove", confirm="yes")
        assert code == (200 if sid in self.model else 409)
        self.model.pop(sid, None)

    def go_back(self, _sid):
        if self.undo is None:
            return
        (sid, before, url, data), self.undo = self.undo, None
        self.ours = self.ours and sid != "Q8"
        assert self.client.post(url, data=data).status_code == 303
        assert self.client.post(url, data=data).status_code == 409  # only once
        self.model.pop(sid, None) if before is None else self.model.update({sid: before})

    def bring_file(self, _sid):
        """An identified work: new, edited here, or removed here. The viewer's own record always wins."""
        status = self.random.choice(list(STATUSES))
        seen = 24 if status == "Completed" else self.random.choice([0, 5, 23, 24, 25])
        content = mal(anime(108, "Long Road", episodes=24, seen=seen, status=status, my_score=7))
        expected = self.expected(
            wanted := (*settled(STATUSES[status], seen, 24), 70, None, None, 0), (status, seen)
        )
        with closing(library.connect(self.root)) as db:
            importing.save_draft(db, importing.formats.read(content))
            draft = importing.load_draft(db)
            assert [s.status for s in draft.steps] == [expected]
            done = importing.confirm(db, self.root, draft.token)
        assert done["kept" if expected == "conflict" else expected] == sum(done.values()) == 1
        if expected == "same" and self.file is None:
            self.written = self.ours = True  # equal from the start: as if the file had written it
        if expected in ("add", "update"):
            self.model["Q8"], self.undo, self.written, self.ours = wanted, None, True, True
        self.file, self.status = (status, seen), "pending" if expected == "pending" else "linked"

    def expected(self, wanted, item):
        here, before = self.model.get("Q8"), self.status
        removed = here is None and (before == "linked" or self.written)
        if here == wanted or before == "linked" and item == self.file and (removed or self.written):
            return "same"
        if wanted[1] > 24:
            return "same" if removed else "pending"
        if here is None:
            return "conflict" if removed else "add"
        return "update" if self.ours else "conflict"

    def check(self):
        with closing(library.connect(self.root)) as db:
            kept = {sid: record(db, sid) for sid in TOTALS}
            assert {sid: r for sid, r in kept.items() if r[0]} == self.model
            assert library.totals(db)["all"] == len(self.model)


@pytest.mark.parametrize("seed", range(6))
def test_any_sequence_keeps_the_list_as_the_viewer_left_it(root, seed):  # noqa: F811
    viewer = Viewer(root, seed)
    actions = ("plan", "save", "save", "advance", "advance", "remove", "go_back", "bring_file", "bring_file")
    for _ in range(60):
        # Half of the steps on the work that also arrives in files, where the decisions meet.
        sid = viewer.random.choice(["Q8", viewer.random.choice(list(TOTALS))])
        getattr(viewer, viewer.random.choice(actions))(sid)
        viewer.check()
