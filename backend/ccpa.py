"""The 13 'specified dark patterns' in Annexure 1 of the CCPA (India)
Guidelines for Prevention and Regulation of Dark Patterns, 2023
(notified 30 Nov 2023 under Section 18 of the Consumer Protection Act, 2019)."""

CCPA = {
    1: "False urgency",
    2: "Basket sneaking",
    3: "Confirm shaming",
    4: "Forced action",
    5: "Subscription trap",
    6: "Interface interference",
    7: "Bait and switch",
    8: "Drip pricing",
    9: "Disguised advertisement",
    10: "Nagging",
    11: "Trick question",
    12: "SaaS billing",
    13: "Rogue malwares",
}

# How well plain text / DOM scanning can catch each pattern (shown honestly in reports)
COVERAGE = {
    1: "good", 2: "partial", 3: "good", 4: "partial", 5: "good", 6: "limited",
    7: "limited", 8: "good", 9: "partial", 10: "partial", 11: "partial",
    12: "partial", 13: "good",
}
