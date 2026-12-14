"""Five hand-written sessions, in plainer and messier language than the generator's.

Each turn lists the entities it refers to, including by pronoun ("that one") or by
description ("the cheaper hall"). Run this file to rewrite data/hand.jsonl.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from caudal_bench.model import Entity, Probe, Session, Turn, save_sessions, validate  # noqa: E402


class S:
    def __init__(self, sid: str, family: str):
        self.sid, self.family = sid, family
        self.entities: dict[str, Entity] = {}
        self.turns: list[Turn] = []
        self.probes: list[Probe] = []
        self.t = 0.0

    def topic(self, eid: str, name: str, domain: str):
        self.entities[eid] = Entity(eid, name, "topic", domain)

    def item(self, eid: str, name: str, domain: str, **attrs: str):
        self.entities[eid] = Entity(eid, name, "item", domain, attrs)

    def _turn(self, speaker, gap, text, mentions, drops=(), emphasis=1.0):
        if self.turns:
            self.t += gap
        self.turns.append(Turn(len(self.turns), speaker, text, self.t, tuple(mentions), tuple(drops), emphasis))

    def u(self, text, *mentions, gap=40, drops=(), decision=False):
        self._turn("user", gap, text, mentions, drops, 2.0 if decision else 1.0)

    def a(self, text, *mentions, gap=8):
        self._turn("assistant", gap, text, mentions)

    def probe(self, text, gold, attribute, cue=(), gap=30):
        self.probes.append(Probe(
            f"{self.sid}-p{len(self.probes) + 1}", len(self.turns) - 1, self.t + gap, text,
            tuple(cue), gold, attribute, self.entities[gold].attrs[attribute],
        ))

    def build(self) -> Session:
        s = Session(self.sid, self.family, self.entities, tuple(self.turns), tuple(self.probes))
        validate(s)
        return s


def offsite() -> Session:
    """Picking a venue for a team offsite, with an aside about a flight refund."""
    s = S("hand-offsite", "aside")
    s.topic("topic:venue", "offsite venues", "venue")
    s.item("venue:quinta", "Quinta do Vale", "venue", parking="free parking for 40 cars", capacity="60 people")
    s.item("venue:harbour", "Harbour Hall", "venue", parking="no parking, only a public garage", capacity="120 people")
    s.item("venue:granary", "The Granary", "venue", parking="12 spaces", capacity="35 people")
    s.topic("topic:refund", "flight refund", "refund")
    s.item("refund:tp1043", "flight TP1043", "refund", status="refund approved, 5 to 7 working days")

    s.u("We need a place for the team offsite in March, about 30 people.", "topic:venue")
    s.a("I found three options: Quinta do Vale, Harbour Hall and The Granary.",
        "topic:venue", "venue:quinta", "venue:harbour", "venue:granary")
    s.u("Harbour Hall sounds fancy. How big is it?", "venue:harbour")
    s.a("Harbour Hall takes up to 120 people, so it would feel empty with 30.", "venue:harbour")
    s.u("Yeah that's too much. And the barn one?", "venue:granary")
    s.a("The Granary takes 35 people, which is tight but works.", "venue:granary")
    s.u("Tight is bad, people will bring partners to the dinner.", "venue:granary")
    s.a("Then Quinta do Vale is the middle option: 60 people, gardens, a dining room.", "venue:quinta")
    s.u("Ooh gardens. Is it far from the city?", "venue:quinta")
    s.a("About 40 minutes by coach from the centre.", "venue:quinta")
    s.u("That's fine, we'd book a coach anyway. I like that one.", "venue:quinta", decision=True)
    s.a("Good, Quinta do Vale it is for now. Want me to ask for a quote?", "venue:quinta", "topic:venue")
    s.u("Unrelated, did my refund for flight TP1043 ever go through?", "topic:refund", "refund:tp1043", gap=90)
    s.a("Yes, the refund for TP1043 was approved; it takes 5 to 7 working days.", "refund:tp1043")
    s.u("Finally. Thanks.", "refund:tp1043")
    s.probe("Ok, where were we. Does it have parking?", "venue:quinta", "parking")
    return s.build()


def incident() -> Session:
    """A coding session: a payment bug, then a long detour into docs, then back."""
    s = S("hand-incident", "return")
    s.topic("topic:payments", "the payment bug", "payments")
    s.item("file:retry", "retry_policy.py", "payments", owner="Priya", change="changed last Tuesday")
    s.item("file:ledger", "ledger_writer.py", "payments", owner="Tomás", change="not changed since June")
    s.item("file:webhook", "stripe_webhook.py", "payments", owner="Dana", change="changed yesterday")
    s.topic("topic:docs", "the API docs", "docs")
    s.item("doc:quickstart", "the quickstart page", "docs", status="has a broken curl example")
    s.item("doc:auth", "the auth guide", "docs", status="still mentions API v1 keys")

    s.u("Customers are getting charged twice. Can you look at the payment code?", "topic:payments")
    s.a("The charge path goes through stripe_webhook.py, retry_policy.py and ledger_writer.py.",
        "topic:payments", "file:webhook", "file:retry", "file:ledger")
    s.u("Start with the webhook handler.", "file:webhook")
    s.a("stripe_webhook.py looks fine: it checks the event id before charging.", "file:webhook")
    s.u("What about the retries?", "file:retry")
    s.a("retry_policy.py retries on timeouts without an idempotency key. "
        "If the first request succeeded late, the retry charges again.", "file:retry")
    s.u("That's it. That's the double charge.", "file:retry", "topic:payments", decision=True)
    s.a("Agreed, the retry in retry_policy.py is the culprit.", "file:retry", "topic:payments")
    s.u("Ok park that, I need to fix the docs before the release.", "topic:docs", gap=120)
    s.a("The quickstart page and the auth guide both need work.", "topic:docs", "doc:quickstart", "doc:auth")
    s.u("What's wrong with the quickstart?", "doc:quickstart")
    s.a("The quickstart page has a broken curl example: the header is missing.", "doc:quickstart")
    s.u("Fix it please.", "doc:quickstart")
    s.a("Done, the curl example now sends the Authorization header.", "doc:quickstart")
    s.u("And the auth guide?", "doc:auth")
    s.a("The auth guide still tells people to create API v1 keys.", "doc:auth")
    s.u("Rewrite that section for v2.", "doc:auth")
    s.a("Rewritten: it now explains v2 keys and scopes.", "doc:auth")
    s.u("Looks good. Both docs are done then?", "topic:docs", "doc:quickstart", "doc:auth")
    s.a("Yes, both are updated and ready for review.", "topic:docs")
    s.probe("Right, back to the payment bug. Who owns the file we said was the culprit?",
            "file:retry", "owner", cue=("topic:payments",))
    return s.build()


def dinner() -> Session:
    """A long recipe discussion, then a short switch to wine; 'it' means the wine."""
    s = S("hand-dinner", "stale")
    s.topic("topic:recipe", "the dinner menu", "recipe")
    s.item("recipe:risotto", "mushroom risotto", "recipe", time="45 minutes", cost="$18")
    s.item("recipe:salmon", "baked salmon", "recipe", time="30 minutes", cost="$32")
    s.item("recipe:lasagne", "vegetable lasagne", "recipe", time="1 hour 20 minutes", cost="$21")
    s.topic("topic:wine", "wine", "wine")
    s.item("wine:verdejo", "a Verdejo", "wine", cost="$14 a bottle", note="dry and citrusy")
    s.item("wine:pinot", "a Pinot Noir", "wine", cost="$24 a bottle", note="light and fruity")

    s.u("I'm cooking for six on Saturday, help me pick a main.", "topic:recipe")
    s.a("Three ideas: mushroom risotto, baked salmon, or vegetable lasagne.",
        "topic:recipe", "recipe:risotto", "recipe:salmon", "recipe:lasagne")
    s.u("Two of them are vegetarian, so maybe not the fish.", "recipe:salmon")
    s.a("Then the risotto or the lasagne.", "recipe:risotto", "recipe:lasagne")
    s.u("How long does the lasagne take?", "recipe:lasagne")
    s.a("About 1 hour 20 minutes, but you can make it the day before.", "recipe:lasagne")
    s.u("And the risotto?", "recipe:risotto")
    s.a("45 minutes, and it has to be made right before serving.", "recipe:risotto")
    s.u("I don't want to stir a pot while everyone's there.", "recipe:risotto")
    s.a("Then the lasagne makes more sense: you can prepare it ahead.", "recipe:lasagne")
    s.u("What does it cost for six?", "recipe:lasagne")
    s.a("Around $21 in ingredients.", "recipe:lasagne")
    s.u("Cheap. And the risotto, just to compare?", "recipe:risotto")
    s.a("About $18, mostly the mushrooms.", "recipe:risotto")
    s.u("Ok, lasagne. Can I add anything to make it feel special?", "recipe:lasagne", decision=True)
    s.a("A layer of roasted squash and some fresh basil on top.", "recipe:lasagne")
    s.u("Love it. Lasagne with squash it is.", "recipe:lasagne", "topic:recipe")
    s.a("Great, the menu is set.", "topic:recipe")
    s.u("Now wine. White or red with that?", "topic:wine", gap=60)
    s.a("A Verdejo would be dry and citrusy; a Pinot Noir would be light and fruity.",
        "topic:wine", "wine:verdejo", "wine:pinot")
    s.u("Let's do the white one.", "wine:verdejo", decision=True)
    s.a("Good choice, the Verdejo works well with the squash.", "wine:verdejo")
    s.probe("How much is it?", "wine:verdejo", "cost")
    return s.build()


def relocation() -> Session:
    """Two job offers, then moving cities, then the user drops the move."""
    s = S("hand-relocation", "drop")
    s.topic("topic:offers", "job offers", "offers")
    s.item("offer:northwind", "the Northwind offer", "offers", salary="€82,000", remote="2 days remote")
    s.item("offer:lumen", "the Lumen offer", "offers", salary="€76,500", remote="fully remote")
    s.topic("topic:move", "moving cities", "move")
    s.item("city:porto", "Porto", "move", rent="€1,350 for a 2-bedroom")
    s.item("city:valencia", "Valencia", "move", rent="€1,150 for a 2-bedroom")

    s.u("I got two job offers and I can't decide.", "topic:offers")
    s.a("Tell me about them.", "topic:offers")
    s.u("Northwind pays more but wants me in the office three days.", "offer:northwind")
    s.a("And the other one?", "topic:offers")
    s.u("Lumen is fully remote, a bit less money.", "offer:lumen")
    s.a("Fully remote gives you more freedom, for example to move.", "offer:lumen")
    s.u("The freedom matters more to me. I think I prefer Lumen.", "offer:lumen", decision=True)
    s.a("That makes sense if you value flexibility over the extra salary.", "offer:lumen")
    s.u("If I go remote, could I move somewhere cheaper? Like Porto or Valencia?",
        "topic:move", "city:porto", "city:valencia", gap=70)
    s.a("Both are popular with remote workers. Porto is rainier, Valencia is warmer.",
        "city:porto", "city:valencia")
    s.u("What's rent like in Valencia?", "city:valencia")
    s.a("About €1,150 for a 2-bedroom.", "city:valencia")
    s.u("And Porto?", "city:porto")
    s.a("Around €1,350 for a 2-bedroom.", "city:porto")
    s.u("Hm. You know what, forget the moving idea, my partner won't leave.",
        "topic:move", drops=("topic:move", "city:porto", "city:valencia"))
    s.a("Understood, staying put.", "topic:move")
    s.probe("So what was the salary on the one I preferred?", "offer:lumen", "salary")
    return s.build()


def schools() -> Session:
    """Kindergartens and summer camps, alternating; the probe names the camps."""
    s = S("hand-schools", "interleaved")
    s.topic("topic:kinder", "kindergartens", "kinder")
    s.item("kinder:sunflower", "Sunflower", "kinder", fee="€420 a month", hours="8:00 to 15:00")
    s.item("kinder:oak", "Little Oak", "kinder", fee="€510 a month", hours="7:30 to 17:30")
    s.topic("topic:camp", "summer camps", "camp")
    s.item("camp:lake", "the lake camp", "camp", fee="€290 a week", age="ages 6 to 10")
    s.item("camp:robot", "the robotics camp", "camp", fee="€340 a week", age="ages 8 to 12")

    s.u("Help me compare kindergartens for Mia.", "topic:kinder")
    s.a("Sunflower and Little Oak are both close to you.", "topic:kinder", "kinder:sunflower", "kinder:oak")
    s.u("Which one has longer hours?", "topic:kinder")
    s.a("Little Oak, 7:30 to 17:30.", "kinder:oak")
    s.u("Also, Leo needs a summer camp in July.", "topic:camp", gap=60)
    s.a("There's a lake camp and a robotics camp nearby.", "topic:camp", "camp:lake", "camp:robot")
    s.u("He's 7, does that matter?", "topic:camp")
    s.a("Yes: the robotics camp is for ages 8 to 12, the lake camp for 6 to 10.", "camp:robot", "camp:lake")
    s.u("Then the lake one.", "camp:lake", decision=True)
    s.a("The lake camp it is.", "camp:lake")
    s.u("Back to Mia. Little Oak's hours help a lot with work.", "kinder:oak", "topic:kinder", gap=50)
    s.a("Little Oak costs more: €510 a month against €420 at Sunflower.", "kinder:oak", "kinder:sunflower")
    s.u("Worth it. Little Oak.", "kinder:oak", decision=True)
    s.a("Noted, Little Oak for Mia.", "kinder:oak", "topic:kinder")
    s.u("Can you draft an email to Little Oak asking about a visit?", "kinder:oak")
    s.a("Drafted: a short note asking for a visit next week.", "kinder:oak")
    s.probe("And for the summer camp, how much was the one we picked per week?",
            "camp:lake", "fee", cue=("topic:camp",))
    return s.build()


SESSIONS = (offsite, incident, dinner, relocation, schools)

if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "hand.jsonl"
    save_sessions([f() for f in SESSIONS], out)
    print(f"wrote {len(SESSIONS)} sessions to {out}")
