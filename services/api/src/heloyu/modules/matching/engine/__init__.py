"""The matching engine: pure functions over `Person` values, with no database, cache or network.

`filters.why_not` applies the hard filters in both directions; `scoring.score` ranks what passes with the
versioned MAT-06 rules; `rank.rank` orders candidates reproducibly; `explain.shared_facts` says why in
facts both people may see. The service layer loads `Person` values from PostgreSQL and rechecks every
hard filter there before an offer, an acceptance or a room.
"""
