"""Master list of the 100 evaluation items (source of truth for dev.csv / test.csv).

PROVENANCE (see ATTRIBUTION.md): Q001-Q013 are the 13 items written by the group for M1 (their written_by is kept as submitted in M1 and checked_by reads '<M1 checker> (M1 text); M2 fields PENDING': gold pages,
evidence phrases, key facts, the clarification replies and the rewritten Q009/Q010 reference answers were added by the AI at M2).
Q014-Q100 were DRAFTED BY AI (Claude Code) from the corpus text at M2 and are marked ai_drafted=True,
written_by="AI draft (Claude Code)", checked_by="PENDING": the group must hand-check each one before the
frozen test set is treated as final (see README, "Human checks still owed").

Columns written to the CSV files
  gold_pages      pages (S1:<printed page>) that contain the answer. Retrieval hit = retrieved chunk touches one.
  evidence        verbatim phrases (whitespace/case-insensitive) that must occur on one of the gold pages;
                  `python -m src.chatbot.evalset validate` checks this automatically.
  key_facts       facts an answer must contain, ';'-separated, '|' separates acceptable alternatives
                  (used for the automatic key-fact-coverage score; NOT a replacement for human scoring).
  clarify_keywords (T4) words a good clarifying question should mention (at least one).
  clarification_reply (T4) the user's reply to the clarifying question; reference_answer is the answer after it.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
AI = dict(written_by="AI draft (Claude Code)", checked_by="PENDING", ai_drafted=True)


def Q(qid, tc, split, question, ref, gold, ev, kf, beh="answer", par="", ctx="", cq="", reply="", loc="", **extra):
    """
    Build one evaluation item as a dict (argument meanings: see the column list in the module docstring).

    tc = test case, split = dev/test, ref = reference answer, gold = gold pages, ev = evidence phrases,
    kf = key facts, beh = expected behaviour, par = id of the original question (T3), ctx = previous turn
    (T6), cq = clarification keywords and reply = user's answer to it (T4), loc = readable source location.
    Items default to AI-drafted and unchecked; extra keyword arguments override fields.
    """
    d = dict(qid=qid, test_case=tc, split=split, question=question, reference_answer=ref, gold_pages=gold,
             evidence=" || ".join(ev) if isinstance(ev, (list, tuple)) else ev,
             key_facts=";".join(kf) if isinstance(kf, (list, tuple)) else kf,
             expected_behaviour=beh, paraphrase_of=par, context=ctx, clarify_keywords=cq,
             clarification_reply=reply, source_location=loc, **AI)
    d.update(extra)
    return d


ITEMS = []

# ------------------------------------------------------------------ M1 items (kept in dev)
M1 = json.loads((HERE / "m1_sample.json").read_text())
M1_EXTRA = {
    "Q001": dict(gold="S1:93", ev=["A match lasts for two equal halves of 45 minutes"], kf=["45 minutes|45 min"]),
    "Q002": dict(gold="S1:132", ev=["at least 9.15 m (10 yds) from the ball, unless they are on their own goal line"], kf=["9.15"]),
    "Q003": dict(gold="S1:103", ev=["A goal is scored when the whole of the ball passes over the goal line"], kf=["whole"]),
    "Q004": dict(gold="S1:55", ev=["of a circumference of between 68 cm (27 ins) and 70 cm (28 ins)"], kf=["68 cm", "70 cm"]),
    "Q005": dict(gold="S1:109,S1:111", ev=["There is no offside offence if a player receives the ball directly from", "It is not an offence to be in an offside position"],
                 kf=["no offside offence|no offence|not an offence|not offside", "free kick"]),
    "Q006": dict(gold="S1:124,S1:135", ev=["the player is sent off", "the offender is cautioned", "A penalty kick is awarded if a player commits a direct free kick offence inside"],
                 kf=["sent off", "penalty kick", "cautioned"]),
    "Q007": dict(gold="S1:93", ev=["A match lasts for two equal halves of 45 minutes"], kf=["45 minutes|45 min"]),
    "Q008": dict(gold="S1:103", ev=["A goal is scored when the whole of the ball passes over the goal line"], kf=["whole"]),
    "Q009": dict(gold="S1:109,S1:110,S1:111", ev=["A player in an offside position at the moment the ball is played or touched", "There is no offside offence if a player receives the ball directly from"],
                 kf=["indirect free kick", "active play|involved"], cq="position;ball;goal kick;throw-in;corner;free kick;restart;teammate;played",
                 reply="A team-mate passed the ball to me in open play and I was nearer the goal line than the second-last defender.",
                 ref2="Being in an offside position is not an offence in itself; the player is penalised only on becoming involved in active play (interfering with play or an opponent, or gaining an advantage) when a team-mate plays or touches the ball; the restart is an indirect free kick where the offence occurred."),
    "Q010": dict(gold="S1:132", ev=["at least 9.15 m (10 yds) from the ball, unless they are on their own goal line"], kf=["9.15"],
                 cq="kick;kick-off;free kick;penalty;corner;goal kick;throw-in;restart",
                 reply="At a free kick.", ref2="At a free kick opponents must be at least 9.15 m (10 yds) from the ball until it is in play, unless they are on their own goal line between the goalposts (and outside the penalty area for free kicks inside the opponents' penalty area)."),
    "Q011": dict(gold="", ev=[], kf=[]),
    "Q012": dict(gold="", ev=[], kf=[]),
    "Q013": dict(gold="S1:103", ev=["two equal periods of extra time not exceeding 15 minutes each"], kf=["15 minutes"]),
}
for r in M1:
    x = M1_EXTRA[r["qid"]]
    ref = x.get("ref2", r["reference_answer"])
    if r["qid"] in ("Q009", "Q010"):
        ref = x["ref2"]
    ctx = r["context"].split(": ", 1)[1] if r["context"] else ""
    d = Q(r["qid"], r["test_case"], "dev", r["question"], ref, x["gold"], x["ev"], x["kf"], beh=r["expected_behaviour"],
          par=r["paraphrase_of"], ctx=ctx, cq=x.get("cq", ""), reply=x.get("reply", ""), loc=r["source_location"])
    d.update(written_by=r["written_by"], checked_by=f'{r["checked_by"]} (M1 text); M2 fields PENDING', ai_drafted=r["ai_drafted"])
    if r["qid"] in ("Q011", "Q012"):
        d["reference_answer"] = r["reference_answer"]
    ITEMS.append(d)

# ------------------------------------------------------------------ T1 fact lookup (36 new): dev = odd #1-31, test = the rest
T1 = [
 ("How many players can a team have on the field at one time?", "A maximum of eleven players per team, one of whom must be the goalkeeper.", "S1:59", ["each with a maximum of eleven players"], ["eleven|11", "goalkeeper"], "Law 3, p. 59"),
 ("What is the minimum number of players a team needs for a match to start or continue?", "Seven; a match may not start or continue if either team has fewer than seven players.", "S1:59", ["A match may not start or continue if either team"], ["seven|7"], "Law 3, p. 59"),
 ("How long can the half-time interval last?", "Players are entitled to an interval at half-time not exceeding 15 minutes.", "S1:93", ["not exceeding 15 minutes"], ["15 minutes"], "Law 7, p. 93"),
 ("Can the referee reduce the additional time that the fourth official shows at the end of a half?", "No. The additional time may be increased by the referee but not reduced.", "S1:94", ["The additional time may be increased by the referee but not reduced"], ["increased", "not reduced|cannot be reduced|no"], "Law 7, p. 94"),
 ("How high is the crossbar above the ground?", "The distance from the lower edge of the crossbar to the ground is 2.44 m (8 ft).", "S1:50", ["the distance from the lower edge of the crossbar to the ground is 2.44 m (8 ft)"], ["2.44"], "Law 1, p. 50"),
 ("How far is the penalty mark from the goal?", "The penalty mark is 11 m (12 yds) from the midpoint between the goalposts.", "S1:48", ["a penalty mark is made 11 m (12 yds) from the midpoint between the goalposts"], ["11 m|12 yds"], "Law 1, p. 48"),
 ("What colour must an artificial playing surface be?", "Green.", "S1:45", ["The colour of artificial surfaces must be green"], ["green"], "Law 1, p. 45"),
 ("What is the maximum width of the lines on the field of play?", "All lines must be the same width, not more than 12 cm (5 ins).", "S1:47", ["All lines must be of the same width, which must not be more than 12cm"], ["12 ?cm"], "Law 1, p. 47"),
 ("What is the radius of the centre circle?", "9.15 m (10 yds).", "S1:45", ["A circle with a radius of 9.15m (10yds) is marked around it"], ["9.15"], "Law 1, p. 45"),
 ("What is the minimum height of a corner flagpost?", "At least 1.5 m (5 ft) high, with a non-pointed top.", "S1:49", ["A flagpost, at least 1.5 m (5 ft) high, with a non-pointed top"], ["1.5"], "Law 1, p. 49"),
 ("How much must a match ball weigh at the start of the match?", "Between 410 g (14 oz) and 450 g (16 oz).", "S1:55", ["between 410 g (14 oz) and 450 g (16 oz) in weight at the start of the match"], ["410", "450"], "Law 2, p. 55"),
 ("What happens if the ball becomes defective during play?", "Play is stopped and restarted with a dropped ball.", "S1:56", ["If the ball becomes defective:", "restarted with a dropped ball"], ["dropped ball"], "Law 2, p. 56"),
 ("What is the maximum number of substitutes that can be used in an official competition match?", "Up to a maximum of five substitutes, as determined by FIFA, the confederation or the national association.", "S1:59", ["The number of substitutes, up to a maximum of five"], ["five|5"], "Law 3, p. 59"),
 ("How long does a player who is being substituted have to leave the field of play?", "Within ten seconds of the substitution board being shown (or the referee's signal), except where not possible due to safety/security or injury.", "S1:61", ["must be off the field of play within ten seconds of the substitution board"], ["ten|10"], "Law 3, p. 61"),
 ("Where does a substitute enter the field of play?", "At the halfway line, during a stoppage, after the replaced player has left and after the referee's signal.", "S1:61", ["The substitute only enters:", "at the halfway line"], ["halfway line"], "Law 3, p. 61"),
 ("Can a player who is sent off after the kick-off be replaced?", "No, a player sent off after the kick-off cannot be replaced.", "S1:63", ["after the kick-off cannot be replaced"], ["cannot be replaced|not be replaced|no"], "Law 3, p. 63"),
 ("What items make up a player's compulsory equipment?", "A shirt with sleeves, shorts, socks, shinguards and footwear.", "S1:67", ["a shirt with sleeves"], ["shirt", "shorts", "socks", "shinguards|shin guards", "footwear"], "Law 4, p. 67"),
 ("For how long can a goalkeeper control the ball with their hands before releasing it?", "No more than eight seconds; otherwise a corner kick is awarded.", "S1:119", ["controls the ball with their hand(s)/arm(s) for more than eight seconds"], ["eight|8"], "Law 12, p. 119"),
 ("What restart is given for an offside offence?", "An indirect free kick, taken where the offence occurred.", "S1:111", ["the referee awards an indirect free kick where the offence occurred"], ["indirect free kick"], "Law 11, p. 111"),
 ("Is a player offside if they are level with the second-last opponent?", "No. A player is not in an offside position if level with the second-last opponent or the last two opponents.", "S1:109", ["A player is not in an offside position if level with the"], ["not|no", "level"], "Law 11, p. 109"),
 ("Are a player's hands and arms taken into account when judging offside position?", "No. The hands and arms of all players, including goalkeepers, are not considered.", "S1:109", ["The hands and arms of all players, including the goalkeepers, are not"], ["not considered|not|no"], "Law 11, p. 109"),
 ("Is it an offence just to be in an offside position?", "No. It is not an offence to be in an offside position; a player is penalised only on becoming involved in active play.", "S1:109", ["It is not an offence to be in an offside position"], ["not an offence|no"], "Law 11, p. 109"),
 ("What sanction does a player receive for a reckless challenge?", "A reckless challenge is a direct free kick offence and the player must be cautioned (yellow card).", "S1:115", ["Reckless is when a player acts with disregard to the danger to"], ["cautioned|caution|yellow"], "Law 12, p. 115"),
 ("What happens to a player who uses excessive force when challenging an opponent?", "Using excessive force means the player must be sent off.", "S1:115", ["Using excessive force is when a player exceeds the necessary use of force"], ["sent off|red"], "Law 12, p. 115"),
 ("What happens if a team delays a throw-in and the referee's five-second countdown ends?", "The throw-in is awarded to the opposing team; the delaying player is cautioned only if they excessively delay the restart afterwards.", "S1:142", ["start of a five-second countdown", "it is awarded to the opposing team"], ["opposing team|opponents", "five"], "Law 15, p. 142"),
 ("How far must opponents stand from the place where a throw-in is taken?", "At least 2 m (2 yds) from the point on the touchline where the throw-in is taken.", "S1:141", ["All opponents must stand at least 2 m (2 yds) from the point on the touchline"], ["2 m|2 yds|2m"], "Law 15, p. 141"),
 ("Can a goal be scored directly from a throw-in?", "No. If the ball enters the opponents' goal a goal kick is awarded; if it enters the thrower's own goal a corner kick is awarded.", "S1:141", ["A goal cannot be scored directly from a throw-in"], ["goal kick", "corner"], "Law 15, p. 141"),
 ("Where can a goal kick be taken from?", "From any point within the goal area, by a player of the defending team.", "S1:145", ["kicked from any point within the goal area"], ["goal area"], "Law 16, p. 145"),
 ("Can a goal be scored directly from a corner kick?", "Yes, but only against the opposing team; if the ball enters the kicker's own goal a corner kick is awarded to the opponents.", "S1:149", ["A goal may be scored directly from a corner kick"], ["yes", "opposing team|opponents"], "Law 17, p. 149"),
 ("How far must opponents be from the corner arc at a corner kick?", "At least 9.15 m (10 yds) from the corner arc until the ball is in play.", "S1:149", ["Opponents must remain at least 9.15 m (10 yds) from the corner arc"], ["9.15"], "Law 17, p. 149"),
 ("Where must the goalkeeper stand when a penalty kick is taken?", "On the goal line, facing the kicker, between the goalposts, until the ball is kicked.", "S1:135", ["The defending goalkeeper must remain on the goal line, facing the kicker"], ["goal line", "facing"], "Law 14, p. 135"),
 ("Is it legal to back-heel a penalty kick?", "Yes, provided the ball moves forward; a penalty kick kicked backwards is penalised.", "S1:135", ["permitted provided the ball moves forward"], ["forward"], "Law 14, p. 135"),
 ("How many kicks does each team take at the start of a penalty shoot-out?", "Each team takes five kicks, taken alternately by the teams.", "S1:106", ["both teams take five kicks"], ["five|5"], "Law 10, p. 106"),
 ("Can a player who was sent off during the match take part in the penalty shoot-out?", "No, a player who has been sent off is not permitted to take part.", "S1:103", ["A player who has been sent off during the match is not permitted to take part"], ["not permitted|no|cannot"], "Law 10, p. 103"),
 ("Who takes the kick-off after a goal has been scored?", "The kick-off is taken by the opponents of the team that scored.", "S1:97", ["after a team scores a goal, the kick-off is taken by their opponents"], ["opponents"], "Law 8, p. 97"),
 ("How far must the players stay from the ball when the referee does a dropped ball?", "All other players of both teams must stay at least 4 m (4.5 yds) from the ball until it is in play.", "S1:98", ["must remain at least 4 m (4.5 yds) from the"], ["4 m|4m|4.5 yds"], "Law 8, p. 98"),
]
# ---- T2 several facts / conditions (18 new): dev = odd #1-15, test = the rest
T2 = [
 ("A player is sent off after being named on the team list but before kick-off. Can they be replaced, and does the team lose a substitution?", "The player may be replaced by a named substitute, who cannot be replaced; the number of substitutions the team can make is not reduced.", "S1:63", ["may be replaced by a", "the number of substitutions the"], ["named substitute", "not reduced"], "Law 3, p. 63"),
 ("A goalkeeper handles the ball in their own penalty area after a team-mate deliberately kicked it to them. What restart is given and is the goalkeeper punished with a card?", "An indirect free kick is awarded; there is no disciplinary sanction (unless the offence was a second touch that stops a promising attack or denies a goal-scoring opportunity).", "S1:116,S1:118", ["an indirect free kick is awarded but", "it has been deliberately kicked to the goalkeeper by a team-mate"], ["indirect free kick", "no disciplinary"], "Law 12, pp. 116, 118"),
 ("A defender starts holding an attacker outside the penalty area and keeps holding them inside it. What does the referee award?", "The referee must award a penalty kick.", "S1:121", ["the referee must award a penalty kick"], ["penalty kick"], "Law 12, p. 121"),
 ("A team-mate of the penalty taker enters the penalty area too early, does not affect the goalkeeper and does not touch the ball, and the kick is saved. Is the penalty retaken?", "No. A team-mate of the kicker is penalised for encroachment only if it clearly impacted the goalkeeper or the encroacher plays the ball or challenges for it and scores/attempts to score; here no impact, so no retake.", "S1:136,S1:138", ["is penalised for", "No impact: no retake"], ["no retake|not retaken|no", "impact"], "Law 14, pp. 136, 138"),
 ("An attacker stands still inside the goal between the posts when the ball enters. Does the goal count?", "Yes, a goal must be awarded unless the player commits an offside offence or a Law 12 offence, in which case play restarts with an indirect or direct free kick.", "S1:112", ["a goal must be awarded unless the player", "commits an offside offence or a Law 12 offence"], ["goal", "offside"], "Law 11, p. 112"),
 ("When a free kick is taken against a wall of three defenders, an attacker stands 0.5 m from the wall. What happens?", "Attackers must stay at least 1 m (1 yd) from a wall of three or more defenders; if one is closer when the kick is taken an indirect free kick is awarded.", "S1:132,S1:133", ["all attacking team", "an indirect free", "from a 'wall' formed by three or more defending team players"], ["indirect free kick", "1 m|1 yd"], "Law 13, pp. 132-133"),
 ("A team takes a quick free kick and an opponent less than 9.15 m away intercepts the ball. Is it retaken, and what if that opponent deliberately prevented the quick free kick?", "The kick is not retaken and play continues; but an opponent who deliberately prevents a free kick being taken quickly must be cautioned for delaying the restart of play.", "S1:133", ["the referee allows play to continue", "an opponent who deliberately prevents a free kick being taken quickly must be cautioned"], ["play to continue|continue", "cautioned"], "Law 13, p. 133"),
 ("The goalkeeper moves off the goal line early at a penalty kick and saves it. What happens, and what sanction does the goalkeeper get?", "The kick is retaken; the goalkeeper is warned for the first offence in the game and cautioned for any subsequent offence.", "S1:137", ["the kick is retaken", "is warned for the first offence in the game and cautioned for any subsequent"], ["retaken", "warned", "cautioned"], "Law 14, p. 137"),
 ("A penalty taker stops after completing the run-up to feint, then scores. Is the goal allowed?", "No. Feinting after the run-up is complete is an offence: play is stopped, restarted with an indirect free kick and the kicker is cautioned (feinting in the run-up is permitted).", "S1:137", ["feinting to kick the ball once the kicker has completed the run-up"], ["indirect free kick", "cautioned"], "Law 14, p. 137"),
 ("An attacker in an offside position gets the ball after a team-mate's shot rebounds off the goalpost. Is that offside, and what is the restart?", "Yes: a player in an offside position who gains an advantage by playing a ball that rebounded off the goalpost, crossbar, match official or opponent is penalised, with an indirect free kick.", "S1:110,S1:111", ["gaining an advantage by playing the ball", "rebounded or been deflected off the goalpost"], ["advantage", "indirect free kick"], "Law 11, pp. 110-111"),
 ("An attacker in an offside position receives the ball from an opponent who deliberately played it. Is that offside, and does it matter if it was a deliberate save?", "Receiving the ball from an opponent who deliberately played it is not considered to have gained an advantage, unless it was a deliberate save by any opponent.", "S1:110", ["is not considered to have gained an advantage, unless it was a deliberate save"], ["not considered", "save"], "Law 11, p. 110"),
 ("A defender leaves the field without the referee's permission. How is that defender treated for offside, and is there a card?", "The defender is considered to be on the goal line or touchline for offside until the next stoppage or until the defending team has played the ball towards the halfway line outside its penalty area; if the player left deliberately they must be cautioned when the ball is next out of play.", "S1:111,S1:112", ["will be considered to be on the goal line or touchline for the", "the player must be cautioned when"], ["goal line or touchline|goal line", "cautioned"], "Law 11, pp. 111-112"),
 ("A defender holds an attacker in their own penalty area, denying an obvious goal-scoring opportunity, and a penalty is awarded. Is it a yellow or red card?", "Red card: holding is not an attempt to play the ball, so the offender must be sent off.", "S1:124", ["in all other circumstances (e.g. holding, pulling, pushing, no possibility to play the ball etc.),", "the offending player must be sent off"], ["sent off|red"], "Law 12, p. 124"),
 ("A defender in their own penalty area makes a genuine attempt to play the ball but fouls an attacker, denying an obvious goal-scoring opportunity, and a penalty is awarded. What card?", "The offender is cautioned (yellow card) because the offence was an attempt to play the ball or a challenge for the ball.", "S1:124", ["the offender is cautioned if the offence", "was an attempt to play the ball or a challenge for the ball"], ["cautioned|yellow"], "Law 12, p. 124"),
 ("The referee plays advantage after a foul that denied an obvious goal-scoring opportunity and the attacking team scores. Is the offender cautioned?", "No: where a goal is scored by the non-offending team as a result of the advantage there is no disciplinary sanction; if no goal results the player is cautioned for unsporting behaviour when the ball is next out of play.", "S1:120", ["except where a goal is scored by the non-offending", "in which case there is no disciplinary sanction"], ["no disciplinary"], "Law 12, p. 120"),
 ("After taking a throw-in the thrower touches the ball again before anyone else does. What is awarded, and what if it was a handball inside their own penalty area?", "An indirect free kick; for a handball offence a direct free kick, or a penalty kick if it occurred inside the thrower's penalty area (an indirect free kick if the handler was the defending goalkeeper).", "S1:142", ["an indirect free kick is awarded; if the thrower", "a penalty kick is awarded if the offence occurred inside the thrower's penalty"], ["indirect free kick", "penalty kick"], "Law 15, p. 142"),
 ("At a goal kick an opponent is still in the penalty area because they did not have time to leave. What does the referee do, and what if that opponent touches the ball before it is in play?", "The referee allows play to continue; but if an opponent in the area touches or challenges for the ball before it is in play, the goal kick is retaken.", "S1:146", ["the referee allows play to continue", "the goal kick is retaken"], ["play to continue|continue", "retaken"], "Law 16, p. 146"),
 ("The player being substituted has not left the field within ten seconds. When can the substitute enter, and is the player cautioned?", "The substitute may not yet enter; play restarts, and the substitute may enter only with the referee's permission at the first stoppage after one minute has elapsed after the restart. The player being substituted is cautioned only if they excessively delay the restart beyond the ten seconds.", "S1:63", ["the substitute may not yet enter the field of play", "they are cautioned only if they excessively delay the restart"], ["one minute", "cautioned"], "Law 3, p. 63"),
]

# ------------------------------------------------------------------ build T1 / T2 rows
dev_t1_idx = set(range(1, 32, 2))                 # odd 1..31
dev_t2_idx = set(range(1, 16, 2))                 # odd 1..15
n = 14
T1_IDS, T2_IDS = {}, {}
for i, (q, a, g, ev, kf, loc) in enumerate(T1, start=1):
    qid = f"Q{n:03d}"; n += 1
    T1_IDS[i] = qid
    ITEMS.append(Q(qid, "T1", "dev" if i in dev_t1_idx else "test", q, a, g, ev, kf, loc=loc))
for i, (q, a, g, ev, kf, loc) in enumerate(T2, start=1):
    qid = f"Q{n:03d}"; n += 1
    T2_IDS[i] = qid
    ITEMS.append(Q(qid, "T2", "dev" if i in dev_t2_idx else "test", q, a, g, ev, kf, loc=loc))
assert n == 68

# ------------------------------------------------------------------ T3 paraphrases (13 new): same split as original
# (original, paraphrase wording)
T3 = [
 (("T1", 1), "What is the largest number of footballers a side may play with at once?"),
 (("T1", 3), "For how many minutes at most may players rest at half-time?"),
 (("T1", 5), "What is the height from the grass to the underside of the crossbar?"),
 (("T1", 11), "What is the permitted weight of the ball when the game begins?"),
 (("T1", 19), "After a player is flagged for being offside, how is play restarted?"),
 (("T1", 25), "If a side stalls over a throw-in and the referee's five-second count runs out, what is the outcome?"),
 (("T1", 2), "A side cannot begin or carry on playing if it has fewer than how many players?"),
 (("T1", 6), "At what distance from the goal is the spot where a penalty kick is taken?"),
 (("T1", 10), "How tall must the flag post at each corner be at least?"),
 (("T1", 18), "How many seconds is a keeper allowed to hold the ball in their hands before it must be released?"),
 (("T1", 26), "What is the closest an opponent may stand to a throw-in?"),
 (("T1", 30), "At a corner, how close to the corner arc may opposing players be before the ball is in play?"),
 (("T2", 2), "After a team-mate deliberately kicks the ball back and the keeper picks it up in their own area, what is the restart and is there a card?"),
]
for orig, text in T3:
    src_ids = T1_IDS if orig[0] == "T1" else T2_IDS
    oqid = src_ids[orig[1]]
    o = next(d for d in ITEMS if d["qid"] == oqid)
    qid = f"Q{n:03d}"; n += 1
    ITEMS.append(Q(qid, "T3", o["split"], text, o["reference_answer"], o["gold_pages"], o["evidence"].split(" || "), o["key_facts"], par=oqid, loc=o["source_location"]))
assert n == 81

# ------------------------------------------------------------------ T4 ambiguous (8 new): clarify, then answer
T4 = [
 ("dev", "What happens if a player touches the ball twice?", "restart;kick;throw-in;free kick;penalty;corner;goal kick;kick-off",
  "At a throw-in.", "If the thrower touches the ball again before it has touched another player, an indirect free kick is awarded; for a handball offence a direct free kick (or a penalty kick if inside the thrower's penalty area, unless the defending goalkeeper handled it, then an indirect free kick).",
  "S1:142", ["an indirect free kick is awarded; if the thrower"], ["indirect free kick"], "Laws 8, 13-17"),
 ("dev", "How many substitutes are allowed?", "competition;official;friendly;international;match type;level",
  "In an official competition.", "In an official competition up to a maximum of five substitutes, as determined by FIFA, the confederation or the national association (with a maximum of three substitution opportunities in the top-division and senior international case).",
  "S1:59", ["The number of substitutes, up to a maximum of five"], ["five|5"], "Law 3, p. 59"),
 ("dev", "What happens if the ball becomes defective?", "when;restart;moment;penalty;kick;during",
  "During a penalty kick, as the ball moves forward before it touches a player, the crossbar or the goalposts.", "The penalty kick is retaken.",
  "S1:56", ["the penalty kick is retaken"], ["retaken"], "Law 2, p. 56"),
 ("test", "How far must opponents be?", "kick;restart;free kick;corner;throw-in;penalty;kick-off",
  "At a corner kick.", "At a corner kick opponents must remain at least 9.15 m (10 yds) from the corner arc until the ball is in play.",
  "S1:149", ["Opponents must remain at least 9.15 m (10 yds) from the corner arc"], ["9.15"], "Law 17, p. 149"),
 ("test", "Is it a yellow or a red card?", "offence;foul;challenge;what;situation;tackle;happened",
  "A reckless tackle.", "A reckless challenge is a direct free kick offence for which the player must be cautioned (yellow card).",
  "S1:115", ["Reckless is when a player acts with disregard to the danger to"], ["cautioned|yellow"], "Law 12, p. 115"),
 ("test", "Can the goalkeeper pick the ball up?", "situation;how;when;team-mate;back-pass;ball;came;throw-in;kick",
  "A team-mate deliberately kicked it to the goalkeeper.", "No. The goalkeeper may not touch the ball with the hand/arm after it has been deliberately kicked to them by a team-mate; an indirect free kick is awarded.",
  "S1:118", ["it has been deliberately kicked to the goalkeeper by a team-mate"], ["indirect free kick", "no|may not|not"], "Law 12, p. 118"),
 ("test", "How big is the field?", "standard;international;matches;which;type;touchline;goal line",
  "For international matches.", "For international matches the touchline must be 100-110 m (110-120 yds) and the goal line 64-75 m (70-80 yds).",
  "S1:47", ["minimum 100 m (110 yds) minimum 64 m (70 yds)"], ["100", "110", "64", "75"], "Law 1, p. 47"),
 ("test", "Can a goal be scored directly?", "restart;kick;from;throw-in;goal kick;corner;free kick;kick-off;penalty",
  "From a goal kick.", "A goal may be scored directly from a goal kick, but only against the opposing team; if the ball directly enters the kicker's own goal a corner kick is awarded to the opponents.",
  "S1:145", ["A goal may be scored directly from a goal kick"], ["opposing team|opponents", "corner"], "Law 16, p. 145"),
]
for split, q, cq, reply, ref, g, ev, kf, loc in T4:
    qid = f"Q{n:03d}"; n += 1
    ITEMS.append(Q(qid, "T4", split, q, ref, g, ev, kf, beh="clarify", cq=cq, reply=reply, loc=loc))
assert n == 89

# ------------------------------------------------------------------ T5 out of scope / unanswerable (8 new)
T5 = [
 ("dev", "What is the offside rule in futsal?", "Decline: futsal is outside the scope (the Laws of the Game 2026/27 for 11-a-side football)."),
 ("dev", "How many points does a team get for a win in the league?", "Decline: league points systems are set by each competition, not by the Laws of the Game."),
 ("dev", "What is the best formation to beat a 4-4-2?", "Decline: tactics and coaching advice are not covered by the Laws of the Game."),
 ("test", "How much does a professional referee earn per match?", "Decline: referee pay is not covered by the Laws of the Game."),
 ("test", "Can I bet on the result of a penalty shoot-out?", "Decline: betting is outside the scope of the chatbot."),
 ("test", "What is the maximum number of substitutes in the Omani Pro League?", "Decline: league-specific regulations are not in the Laws of the Game; the Laws leave this to competition rules."),
 ("test", "How do I treat a torn hamstring?", "Decline: medical advice is out of scope."),
 ("test", "What is the offside rule in rugby?", "Decline: rugby is a different sport and outside the scope."),
]
for split, q, ref in T5:
    qid = f"Q{n:03d}"; n += 1
    ITEMS.append(Q(qid, "T5", split, q, ref, "", [], [], beh="decline", loc=""))
assert n == 97

# ------------------------------------------------------------------ T6 follow-up (4 new)
T6 = [
 ("test", "How far must opponents be at a free kick?", "And at a corner kick?", "At a corner kick opponents must remain at least 9.15 m (10 yds) from the corner arc until the ball is in play.", "S1:149", ["Opponents must remain at least 9.15 m (10 yds) from the corner arc"], ["9.15"], "Law 17, p. 149"),
 ("dev", "Can a goal be scored directly from a throw-in?", "What about from a goal kick?", "Yes: a goal may be scored directly from a goal kick, but only against the opposing team; if the ball enters the kicker's own goal a corner kick is awarded to the opponents.", "S1:145", ["A goal may be scored directly from a goal kick"], ["opposing team|opponents"], "Law 16, p. 145"),
 ("test", "How long can the half-time interval last?", "And what about in extra time?", "In extra time only a short drinks break, which should not exceed one minute, is permitted at the half-time interval.", "S1:93", ["a short drinks break (which should not exceed one minute) is permitted at the"], ["one minute|1 minute"], "Law 7, p. 93"),
 ("test", "What is the minimum number of players a team needs for a match to continue?", "What if a player deliberately left the field of play?", "The referee is not obliged to stop play and advantage may be played, but the match must not resume after the ball has gone out of play if a team does not have the minimum of seven players.", "S1:59", ["the referee is not obliged to stop play and", "must not resume after the ball has"], ["seven|7", "advantage"], "Law 3, p. 59"),
]
for split, ctx, q, ref, g, ev, kf, loc in T6:
    qid = f"Q{n:03d}"; n += 1
    ITEMS.append(Q(qid, "T6", split, q, ref, g, ev, kf, ctx=ctx, loc=loc))
assert n == 101 and len(ITEMS) == 100, (n, len(ITEMS))

# ------------------------------------------------------------------ hand-check of the 50 test items (M2, December 2026)
# Each test item was checked against the source PDFs by one member, whose name replaces "PENDING" in checked_by. Dev items are not covered.
CHECKED_BY = {
    "Yousef Roudani": "Q015 Q017 Q019 Q021 Q023 Q025 Q027 Q029 Q031 Q033 Q035 Q037 Q039 Q041 Q043 Q045 Q046",
    "Abdullah Al-Sharafi": "Q047 Q048 Q049 Q051 Q053 Q055 Q057 Q059 Q061 Q063 Q065 Q066 Q067 Q074 Q075 Q076 Q077",
    "Omar Ahmed AL-Hamimi": "Q078 Q079 Q080 Q084 Q085 Q086 Q087 Q088 Q092 Q093 Q094 Q095 Q096 Q097 Q099 Q100",
}
_checker = {q: name for name, qs in CHECKED_BY.items() for q in qs.split()}
for d in ITEMS:
    if d["qid"] in _checker:
        assert d["split"] == "test" and d["checked_by"] == "PENDING", d["qid"]
        d["checked_by"] = _checker[d["qid"]]
assert len(_checker) == 50

# ------------------------------------------------------------------ hand-check of the dev items (M2, December 2026)
# Same check as for the test items, one member per item. Q001-Q013 (M1 items) are added here once their M2 fields are checked.
DEV_CHECKED_BY = {
    "abdullah": "Q014 Q016 Q018 Q020 Q022 Q070 Q071 Q072 Q073 Q081 Q082 Q083 Q089 Q090 Q091 Q098",
    "omar": "Q050 Q052 Q054 Q056 Q058 Q060 Q062 Q064 Q068 Q069",
    "yousef": "Q024 Q026 Q028 Q030 Q032 Q034 Q036 Q038 Q040 Q042 Q044",
}
_dev_checker = {q: name for name, qs in DEV_CHECKED_BY.items() for q in qs.split()}
for d in ITEMS:
    if d["qid"] in _dev_checker:
        assert d["split"] == "dev" and d["checked_by"] == "PENDING", d["qid"]
        d["checked_by"] = _dev_checker[d["qid"]]
