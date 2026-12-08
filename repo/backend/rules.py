import re

def R(ccpa_id, label, severity, pattern):
    return {"ccpa_id": ccpa_id, "label": label, "severity": severity,
            "pattern": re.compile(pattern, re.I)}

RULES = [
    # 1 False urgency
    R(1, "Scarcity claim", 2, r"\bonly\s+\d+\s+(left|remaining|in stock|rooms?|seats?)\b"),
    R(1, "Time pressure", 2, r"\b(hurry|last chance|offer ends?|ends (today|tonight|soon)|limited[- ]time|deal ends|act now|don'?t miss out)\b"),
    R(1, "Countdown timer", 3, r"\b\d{1,2}\s*:\s*\d{2}\s*:\s*\d{2}\b"),
    R(1, "Social-proof pressure", 1, r"\b\d+\s+(people|others|customers)\s+(are\s+)?(viewing|watching|looking at|bought)\b|\bselling fast\b|\bhigh demand\b"),
    # 2 Basket sneaking
    R(2, "Item auto-added to basket", 3, r"\b(automatically|auto)\s+added to (your )?(cart|basket|order)\b|\bpre-?selected\b"),
    R(2, "Add-on/donation included by default", 2, r"\b(donation|insurance|protection plan|gift wrap)\b.{0,40}\b(added|included|selected)\b"),
    # 3 Confirm shaming
    R(3, "Guilt-trip decline option", 3, r"\bno,? thanks?,? i (don'?t|do not|hate|prefer|like to|would rather)\b|\bi('ll| will) pay (full|more)\b|\bi don'?t (want|like) (to )?(save|saving|discounts?|deals?|miss)\b|\bno,? i (don'?t|do not) (want|care)\b"),
    # 4 Forced action
    R(4, "Forced registration / action", 3, r"\b(sign ?up|register|create an account|subscribe|log ?in)\s+to\s+(continue|proceed|view|see|download|checkout|check out)\b|\bmust (register|subscribe|sign ?up)\b"),
    # 5 Subscription trap
    R(5, "Auto-renewal / trial conversion", 3, r"\bauto-?renew(s|al|ing)?\b|\bfree trial\b.{0,60}\b(charged|billed|renews?)\b|\bbilling starts after\b|\bcard required for (a )?(free )?trial\b"),
    R(5, "Hard-to-cancel wording", 3, r"\bto cancel,? (please )?(call|contact|write|email|visit)\b|\bcancell?ation (requires|must be)\b"),
    # 6 Interface interference
    R(6, "Visual prominence steering", 1, r"\b(recommended|most popular|best value)\b"),
    # 7 Bait and switch
    R(7, "Possible bait and switch", 2, r"\bprice (may|will|is subject to) change\b|\badvertised (price|offer).{0,40}(not available|no longer)\b|\bsold out\b.{0,40}\b(similar|alternative|upgrade)\b"),
    # 8 Drip pricing
    R(8, "Hidden / late fee", 3, r"\b(convenience|handling|service|platform|processing|booking)\s+fees?\b|\badditional (charges|fees) may apply\b|\bplus (applicable )?(taxes|fees|charges)\b|\bexcluding (taxes|fees)\b"),
    # 9 Disguised advertisement
    R(9, "Sponsored / promoted content (check disclosure)", 1, r"\b(sponsored|promoted|advertisement|paid partnership)\b"),
    # 10 Nagging
    R(10, "Repeated prompt", 1, r"\b(allow|enable) notifications\b|\bdownload (our|the) app\b|\brate us\b|\bsubscribe to our newsletter\b|\bget the app\b"),
    # 11 Trick question
    R(11, "Confusing opt-in/opt-out wording", 2, r"\b(uncheck|untick|deselect)\b.{0,50}\b(not|opt|unsubscribe)\b|\bcheck (this )?box if you do not\b|\bdo not (want to )?(not )?(receive|unsubscribe)\b"),
    # 12 SaaS billing
    R(12, "Recurring / usage billing", 2, r"\b(automatically|auto)\s+(charged|billed)\b|\brecurring (payment|charge|billing)\b|\bbilled (monthly|annually|yearly) unless\b|\busage-based (billing|pricing)\b"),
    # 13 Rogue malwares
    R(13, "Scareware message", 3, r"\byour (computer|device|pc|phone|system) (is|has been|may be) (infected|at risk|compromised)\b|\bvirus(es)? (detected|found)\b|\byou have \d+ viruses\b|\bcall (microsoft|apple|windows) support\b"),
]
