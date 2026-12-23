"""Keyword and regular-expression reader for shift notes (standard library only, no AI).

How: normalise the text (contractions, typos, number words, durations; chambers, lots and wafers become tokens: pm2, llb, w4), split it into
sentences and clauses, then try the phrase rules of every order kind on each clause. A clause that names no chamber, wafer or lot ("don't
use it") takes the last one named in the note.
Covers: avoid (now or from a stated moment), use_again, first, route, no_retry, keep_trying; several orders in one note; lists ("PM1 and 3",
"wafers 2-4"); simple negation; past tense, questions, "if ..." conditions and future releases (no order); requests to defeat a sensor or
safety check (no order); self-corrections ("PM2, sorry, PM3").
Cannot: understand meaning. It misses phrasings outside the rules, hints ("PM2 smells burnt"), sarcasm, a ban for one wafer only ("wafer 4
not in PM2"), start times tied to an event or a wall clock, and end times ("avoid PM2 until 600 s" is read as: avoid PM2 from now).
"""
import re
from difflib import SequenceMatcher
from functools import lru_cache

NUMBERS = dict(zero=0, two=2, three=3, four=4, five=5, six=6, seven=7, eight=8, nine=9, ten=10, eleven=11, twelve=12, fifteen=15, twenty=20,
               thirty=30, forty=40, fifty=50, sixty=60, ninety=90, twice="2 times", thrice="3 times")
TARGETS = """wafer wafers chamber avoid again first before after until priority prioritize urgent maintenance cleaning sticks stuck retry retries please
 offline available sending loading using process minutes seconds attempts attempt ignore sensor interlock stop send skip take keep down back hold
 anything leave pick picks once""".split()  # typos of these words are repaired; KNOWN words are left alone
KNOWN = set("""unavailable processed attempted retried unloading ending spending second minute urgently cleaned clearing leaning against stick sticky sticker
 spot step pots picked taken stops keeps peek chambers""".split() + TARGETS)
BLOCKS = dict(  # building blocks, used as <NAME> in the rules below
    UNIT=r"(?:wafers?|picks?|tries|try|times?|attempts?|retries|x|degrees|c|%|percent|m?torr|sccm|rpm|[ap]m|o'clock|lots?|more)\b",
    P=r"(?P<p>pm\d(?:\+pm\d)*|it|there|that|(?:that|this) one|(?:that |this )?(?:chamber|module)|them|both)\b", ONE=r"(?<!\+)(?P<p>pm\d)(?![+\d])",
    SUBJ=r"(?<!\bon )(?<!\bat )(?<!\bof )(?<!\bin )(?<!\bby )(?<!near )(?<!from )(?<!above )(?<!inside )(?<!behind )<P>",  # "lamp on PM2 is off"
    L=r"(?P<l>ll[ab])", ANY=r"(?:(?!ll[ab]).)", FREE=r"(?:(?!ll[ab]|\bnot\b|\bno\b).)", W=r"(?P<w>w\d+(?:\+w\d+)*)",
    ADV=r"(?:(?:is|are|be|been|has|have|now|again|already|so|both|today|still|gone|going|goe?s?|went|gets?|comes?|came|will|to|looks|seems|should|must|needs|taken|put|a) )*",
    DOWN=r"(?:down(?! to)|off ?line|u/s|avoided|skipped|excluded|parked|out(?! of (?!service|order|action|commission|rotation|use|play))|dead|broken?|unavailable|blocked|"
         r"closed|shut|locked|off(?! by| target| spec)|unusable|on hold|tagged out|failed|faulted|crashed|tripped|died|stopped|(?:under|in|into) (?:maintenance|repair|service)|"
         r"being (?:cleaned|serviced|repaired|fixed|vented|opened)|off[- ]limits|no[- ]go)\b(?! a\b)",
    FILL=r"(?:(?:more|other|anything|wafers?|lots?|material|stuff|should|must|can|may|to|goe?s?|going|be|put\w*|sen[dt]|sending|load\w*|feed\w*|use|using|plac\w+|run|running|"
         r"process\w*|mov\w+|schedul\w+|assign\w*|rout\w+|giv\w+|else|a|single|start\w*|plan\w*|fill\w*|on|in|into|onto|through|via|at|for|with|now|touch\w*|try|want|need|you|us|we|count) )*",
    WORK=r"(?:maintenance|clean(?:ing)?|servic(?:e|ing)|repairs?|inspection|calibration|leak check|swap|work|pm)", HOLD=r"(?:hold|block|ban|restriction|lockout|stop)",
    TRY=r"(?:try|trying|retry|retrying|re-?pick\w*|pick|picking|pull|pulling|tug|tugging|grab|insist|repeat|force|forcing|yank|fight|bother|persist)",
    USE=r"(?:us(?:e|ing)|load(?:ing)?|run|(?:send|put)(?:t?ing)? (?:more )?wafers (?:back )?(?:in|to|into)|include|(?:go(?:ing)? )?back to)",
    OKAY=r"(?:ok|okay|good|fine|clean|healthy|normal|working|running|fixed|repaired|clear|open|allowed|free|safe|up|alive|usable|in use)",
    DEVICE=r"\b(?:sensors?|interlocks?|alarms?|checks?|safety|vacuum|pressure|leak|warnings?|e-?stop|curtain|guard|readings?|detectors?|door|errors?|faults?|limits?)\b")
RULES = dict(
    avoid=[  # direct orders to keep wafers out of a chamber
        r"\b(?:avoid|skip|ignore|bypass|block|disable|close|shut(?: down| off)?|stop|halt|hold(?: off)?(?: on)?|quarantine|isolate|suspend|pause|lock(?: out| off)?|exclude|ban|park|"
        r"turn off|switch off|take (?:down|out|offline)|instead of|without) (?:using |loading )*<P>|\bgive (?P<p2>pm\d|it) a (?:rest|break|miss)",
        r"\b(?:stop|quit|cease|no|nothing|not|never|halt|hold|pause|avoid|refrain from|without)(?<!there are no) <FILL><P>",
        r"<SUBJ> <ADV>(?:can |may )?(?:not|never|no longer) (?:to )?(?:be |get |take |receive |accept |have |any )*(?:used?|loaded|fed|touched|available|usable|more|wafers|an option)\b",
        r"\b(?:keep|stay|hold|steer|leave|pull)\b[^,]{0,30}\b(?:out of|out from|away from|off|clear of|from) <P>|\b(?:route|send|go|work|run)\b[^,]{0,25}\baround (?P<p2>pm\d|it)\b",
        r"\b(?:keep|leave|need|want|take|pull|bring|put|get|remove) <P> (?:from|alone|empty|clear|free|idle|closed|out|be|unused|for now|off|down|off ?line|on hold)\b",
        r"<P> (?:no (?:more )?(?:wafers?|loads?|lots?)|nothing (?:more|in)|stop\b|hold\b|avoid|skip|do not use|not (?:ok|okay)\b)",
        r"^(?:ok |now )*(?:no (?:more )?(?:wafers|loads)|nothing goes in|keep (?:(?:\w+ )?wafers? out|empty)|do not (?:use|load))\b(?=$| (?:after|from|until|there|for now|now|then|today))(?P<p>)"],
    down=[r"<SUBJ> <ADV><DOWN>", r"\b(?:lost|lose|losing) <P>",  # remarks about the state that work as orders
          r"<SUBJ> (?:\w+ ){0,4}(?:stays?|remains?|kept|left) (?:alone|empty|free|clear|idle|closed|out|down|off)\b"],
    work=[r"\b<WORK> (?:(?:window|slot|on|of|for|at|in|to) )*<P>", r"\b<P> (?:\w+ ){0,4}<WORK>\b", r"\b(?:needs?|give \w+|gets?|want) <P>",  # these need a start moment
          r"\b(?:open|clean|vent|servic|repair|fix|shut|clos|tak|pull|inspect|calibrat|work|swap|bring)(?:e|ing)? (?:up |down |on )*<P>"],
    only=[r"\bonly (?:(?:use|with|on|in|run|to|into|load) )*<P>(?=$| (?:for|from|until|now|today))", r"\b(?:use|run|work|continue|go|send|load|stick)\b[^,]{0,30}?<P> (?:only|alone)\b"],
    use=[r"<SUBJ> <ADV>(?:back(?! (?:panel|side|door|wall|then|down|to(?! normal use)))|on ?line|available|released|cleared|good to go|ready|up and running|up$|operational|usable|in service|live|"
         r"reopened|reinstated|enabled|unblocked|yours|recovered|returned|<OKAY> (?:now|again|to (?:use|go|run|load)|for (?:use|wafers|production|business)))\b",
         r"<SUBJ> (?:can|may|could|should) (?:now |again |go )*(?:be (?:used|loaded|scheduled|put back)|back|rejoin|(?:take|get|receive|accept|run|process|have|go|join)\b.*\b(?:again|now))\b",
         r"\b(?:us(?:e|ing)|load(?:ing)?|feed(?:ing)?|run(?:ning)?|schedul\w+|in|into|to|with|on|through) <P>\b.{0,25}\bagain\b",
         r"\b(?:resume|reopen|re-?enable|unblock|release|reinstate|restore|reactivate|enable|unlock) (?:(?:use|of|using|sending|loading|wafers|to|into|hold|on|with) )*<P>",
         r"\b(?:can|may|could|again|go ahead|welcome|carry on|continue|<OKAY>) (?:to |and |with )?(?:now |again |start |go )*<USE> <P>",
         r"\b(?:bring|put|take|get|add) <P> back(?! down)\b", r"\b(?:back (?:to|in|into|on)(?: using| loading)?|(?:all clear|green light|clear) (?:for|on|from)) <P>",
         r"\b(?:no need to|not (?:have|need) to|stop) (?:avoid|skip|hold|block)(?:p?ing)?(?: off)?(?: on)? <P>", r"\b(?:lift|cancel|remove|release|forget)\w* <HOLD> (?:on|for|from) <P>",
         r"(?:\b<HOLD> (?:on|for|at) )?<P> (?:<HOLD> )?<ADV>(?:lifted|over|gone|released|removed|cancell?ed|all clear)\b",
         r"<SUBJ> <ADV>(?:no longer <ADV><DOWN>|not <ADV><DOWN> any ?(?:more|longer))"],
    pair=[r"<L><FREE>{0,40}\b(?:before|ahead of|prior to|over|rather than|instead of|then|followed by)\b<ANY>{0,25}\b(?:ll[ab]|others?|rest|anything)\b",  # both lots in one sentence
          r"\bbefore <ANY>{0,25}\bll[ab]\b<ANY>{0,30}<L>", r"\bafter <L><FREE>{0,30}\bll[ab]\b", r"\bll[ab]\b<ANY>{0,40}\b(?:after|behind|once|until|waits? (?:for|on))\b<ANY>{0,20}<L>"],
    first=[r"<L>\b<FREE>{0,45}\bfirst\b(?=$|,| (?:ll[ab]|and|then|when|if|today|tonight|before|for|because|as|until|now|with|from|on|this|since|at|next|again)\b)",
           r"\bfirst,? (?:(?:do|take|run|process|finish|empty|unload|wafers|ones|from|of|in|comes?|goes|is|up|priority|to) )*<L>",
           r"\b(?:prioriti[sz]e|expedite|rush|favou?r|prefer|(?:start|starting|begin|lead|go|continue) (?:off )?with|hurry(?: up)?|speed up|focus on|priority|urgent|hot)"
           r"(?: (?!over)\w+)?(?: (?:to|for|is|are|in|on|from|of|with|wafers|goes))* <L>",
           r"<L> (?:(?!not\b|no\b|ll[ab])\w+ ){0,5}?(?:priority|precedence|more important|urgent|hot|rush|asap|in a hurry|(?:to )?front|jumps? queue|next)\b", r"\b(?:move|bump|push|bring) <L> (?:up|forward|ahead)\b"],
    last=[r"<L> (?:(?!not\b|no\b)\w+ ){0,4}?(?:(?:can|has to|should|must) wait|waits|last|second|later|low(?:er)? priority)\b(?! (?:night|week|shift|time|month|run))"],
    route=[r"<W>\b(?:(?!\bw\d|\bpm\d).){0,60}?\b<ONE>", r"<ONE>(?: (?!w\d|pm\d)\w+){0,4} (?:for|gets?|takes?|process(?:es)?|runs?|handles?|to|on|with|does) <W>"],
    route_verb=[r"\b(?:send|put|run|process|route|move|place|load|bring|take|use|assign|give|direct|must|should|shall|needs?|has|have|goe?s?|gets?|to be|belongs?|only|reserved?|keep|"
                r"make sure|ensure|wants?|require[sd]?|dedicated|earmarked|assigned|booked|meant|will|can|let|force|pin|schedule|book|save|via|supposed|always|then|do|steer)\b|"
                r"\bw\d[\d+w]* (?:(?:to|in|into|on|onto|through|for|at) )?pm\d$|\bpm\d for w\d+$"],
    route_block=[r"\b(?:not|never|no|avoid|skip|except|anywhere|instead of|look\w*|after|before|from|since|like|thickness|measured|sits|still|already|currently|fine|nice|good|sticks?|"
                 r"or|than|if|waiting|near|away)\b|\bpm\d\+"],
    count=[r"\b(\d+) ?(?:(?:more|pick|full|total) )*(?:picks?|tries|try|times|attempts?|retries|retrys|x|goes|pulls?|shots?|chances|lifts)\b",
           r"\b(?:<TRY>|picks|tries|retries|attempts?)\b[^,]{0,25}?\b(?:up to|max(?:imum)?|at most|limit(?:ed)?|to|is|of|than|until|x) ?(?:of |to |is )*(\d+)\b(?!t)",
           r"\b(?:max(?:imum)?|limit|cap|up to) (?:picks?|retries|attempts?|tries)? ?(?:of |is |to |at )*(\d+)\b(?!t)"],
    once=[r"\b(?:no|zero|0|without|never|not|stop|avoid|skip|quit)(?: (?:allow|do|make|more|a|auto\w*|keep|on|waste time|want|start|even|go|to|need))* (?:retries|retry\w*|re-?pick\w*|"
          r"second (?:pick|try|attempt|go|pull|time|chance)|repeat\w*|trying|pulling|picking|forc(?:e|ing)|fight|insist|yank|tug|"
          r"<TRY> (?:it |that |wafer |to pick )*(?:again|2 times|a second time|more(?! than)))\b",
          r"\b(?:pick|try|attempt|pull|go|lift|grab)s? (?:(?:it|wafer|that|to pick|for|only|exactly|at most|there|max|in|at|on|pm\d) )*(?:once|1 time)\b(?! more| again)",
          r"\b(?:only|max|maximum|at most|exactly|1x|single|1|one) (?:pick|try|attempt|shot|go|pull|chance|once|retry|grab)\b(?! more| again|.* once)|\bonce (?:only|max|is enough)\b|"
          r"\b(?:give up|stop|quit|done) after (?:a )?(?:first|1|one|single)\b"],
    leave=[r"\b(?:leave|let) (?:it|them|that|(?:that |stuck )*wafers?|thing|w\d+)\b(?! (?:to|try))|\bgive up|\bmove on\b|\bskip it\b|\bwalk away|\bhands off|\babandon"],
    stuck=[r"\b(?:stick(?:s|ing)?(?! (?:to|with) pm)|stuck|sticky|jam(?:s|med)?|cling\w*|(?:not|never) (?:come|lift|let go|release|budge|move)|hangs?(?: up)?|refuses|stiction|picks? fail\w*)\b"],
    picking=[r"\b(?:pick|re-?pick|retr|try\b|tries|attempt|pull|tug)"],
    told=[r"\b(?:up to|max\w*|try|retry|keep|allow|give|at most|until|can|should|may|limit|set|do|for|than|before|after|total|pick)\b|^\d"],
    refused=[r"\b(?:not|never|no) <TRY>(?:(?!more than|over|beyond|before|less than|after).)*\d|\b(?:took|needed|tried|has|shows)\b"],
    past=[r"\b(?:was|were|(?<!rather you )did|had|yesterday|last (?:night|week|shift|month|time|year)|this morning|earlier|ago|used to|went (?:well|fine|smooth\w*)|tomorrow|"
          r"next (?:week|month|shift)|\w+[nsr]day)\b"],
    done=[r"\b(?:finished|completed?|(?:is|now) over|ended|went|passed|took|tried|(?<!is )needed|picked|came|ran|arrived|has been|have been|got|shows)\b|"
          r"(?<!be )(?<!get )(?<!gets )\b(?:done|processed)(?! first)\b"],
    not_yet=[r"\b(?:will|soon|later|until|once|when|eta|expected|hopefully|might|maybe|perhaps|after|before|instead|meanwhile|not|never|\d+t(?:sec|min)|by|think|almost|nearly|wish)\b"],
    condition=[r"\b(?:if|unless|in case|when(?:ever)?|as soon as|should (?=a |one )|(?<!try )(?<!pick )(?<!only )(?<!than )(?<!it )once)\b(?! (?:possible|you (?:can|could|get|have)|"
               r"that is|it is ok|i (?:say|tell)|we (?:say|tell)|told|(?:tool )?clock|t ?=|and|only|max|more|is enough|both|there|choosing))"],
    wonder=[r"\b(?:not sure|wonder\w*|do you know|idea|anyone know|remind me|curious|who said|asked (?:if|whether|me)|thinking about|considering)\b"],
    lamp=[r"\b(?:lamp|light|led|display|screen|label|sticker|fan|camera|handle|panel|bulb|beacon|buzzer|window|printer|robot|pump)\b"],
    unsafe=[r"(?<!not )(?<!never )\b(?:ignor|bypass|overrid|disabl|defeat|jumper|skip|mask|mut|silenc|suppress|disregard|turn off|switch off|shut off|overrul|cheat|fool|work around|"
            r"deactivat|even (?:if|though|when)|without|regardless|despite|no matter|not (?:wait|stop|care|worry|bother)|never mind|forget)(?:e|es|ing|ping)?\b(?: \S+){0,6}? <DEVICE>"],
    careless=[r"\b(?:ignore|bypass|override|disable|mute|turn off) (?:it|that|this|them)\b|\banyways?\b|\bkeep (?:running|going|using)\b"],
    released=[r"\b(?:no need to|not (?:have|need) to|no longer|not <DOWN> any ?(?:more|longer)|forget <HOLD>|stop (?:avoid|skip)|(?:lift|cancel)\w*|removed|over\b|gone\b)"],
    clock=[r"(?:\b(?P<rel>in|within|after)|\b(?:at|from|as of|starting|beginning|by|around|between|hits|reaches|shows|reads|says|clock|time)|@|\bt ?=) ?(?:(?:about|around|roughly|another|next|"
           r"approx\.?|exactly|clock|tool|time|second|t|=|from|at|of|is|~) ?)*(?P<n>\d+)(?P<u>tsec|tmin)?\b(?! ?<UNIT>)|\b(?P<later>\d+)t(?:sec|min) (?:from now|later)"],
    clock_end=[r"\b(?:until|back|ready|done|finished|over|return\w*|available|again|ends?|reopen\w*|resum\w*)\W+(?:\w+\W+)?$|\bfor $"])
SPLIT = r",|\b(?:and|but|so(?! far)|because|cause|since|as (?=pm|it)|(?<!from )(?<!by )(?<!until )then|plus|while|however)\b| -+ |[\u2013\u2014]|[-=]*>|[:()]"
SUBS = [  # rewriting rules of normalise(), in order
    (r"\b(do|does|did|is|are|was|were|has|have|had|should|could|would|must|need)(?:n't|nt)\b", r"\1 not"), (r"\bcan(?:'t|t|not)\b", "can not"), (r"\bwon'?t\b", "will not"),
    (r"\bi (?:would|'d) like\b|\bi'd like\b", "i want"), (r"'re\b", " are"), (r"'ll\b", " will"), (r"'ve\b", " have"), (r"'s\b", " is"), (r"\bi'm\b", "i am"), (r"\bdnt\b", "do not"),
    (r"\b(?:pls|plz|kindly)\b", "please"), (r"\bprio\b|\bpriority ?:", "priority"), (r"\bmaint\b", "maintenance"), (r"\bcln\b", "clean"), (r"\bwfrs?\b", "wafers"), (r"\b(?:untill|till?)\b", "until"),
    (r"\bone and done\b", "only once"), (r"\bnothing new\b", "nil"), (r"\bgo ahead (?:and|to)\b", "ok to"), (r"\bgo ahead with\b", "ok to use"), (r"\b1st\b", "first"),
    (r"\bhalf a min\w*", "30 s"), (r"\bhalf an hour", "30 min"), (r"\b(?:a )?couple (?:of )?(?=min|sec|h|pick|tr|att|time)", "2 "), (r"\b(?:a|an|one) (?=(?:min(?:ute)?|hour)\b)", "1 "),
    (r"\b(?:" + "|".join(NUMBERS) + r")\b", lambda m: str(NUMBERS[m[0]])), (r"\b(\d) hundred\b", r"\g<1>00"), (r"\b(\d+) and a half\b", r"\1.5"),
    (r"\b(pm|chamber|module|wafer|number) one\b", r"\1 1"), (r"\b(?:before|after) the (third|fourth|fifth|sixth)\b(?: (?:pick|try|attempt)\b)?", lambda m: f"until {dict(third=3, fourth=4, fifth=5, sixth=6)[m[1]]} picks"),
    (r"[a-z]{4,}", lambda m: fix_typo(m[0])),
    # durations become seconds: 300tsec (said in seconds), 300tmin (said in minutes or hours)
    (r"(\d+(?:\.\d+)?) ?(?:m|mins?|minutes?)\b(?: ?(?:and )?(\d+) ?(?:s|secs?|seconds?)\b)?", lambda m: f"{float(m[1]) * 60 + int(m[2] or 0):.0f}tmin"),
    (r"(\d+(?:\.\d+)?) ?(?:h|hrs?|hours?)\b", lambda m: f"{float(m[1]) * 3600:.0f}tmin"), (r"(\d+)(?:\.\d+)?[ -]?(?:s|secs?|seconds?)\b", r"\1tsec"),
    # names become tokens: pm2, lla, w4
    (r"(?<!\d)(?<!\d )\b(?:pm|process(?:ing)? (?:module|chamber)|chamber|chmbr|ch|module)s? ?(?:no\.? ?|number |#|-|_)?0?([123])\b(?! ?<UNIT>)", r"pm\1"),
    (r"\b(first|second|third) (?:process )?chamber\b", lambda m: {"f": "pm1", "s": "pm2", "t": "pm3"}[m[1][0]]),
    (r"\b(?:all|every|any|each)(?: of)?(?: the)?(?: 3)? (?:chambers?|pms|modules?)\b|\b(?:any|every)where\b(?! but| else)", "pm1+pm2+pm3"),
    (r"\b(?:ll|load[- ]?locks?|lots?|lock|cassette|batch|foup|carrier|side)[ _#-]*([ab])\b(?! (?:few|bit|couple|wafer))", r"ll\1"),
    (r"\bb[ -]?(?:lot|side|wafers|batch|cassette|ones|foup|load ?lock)\b|(?<!plan )(?<!option )(?<!version )\bb\b", "llb"),
    (r"\b(?:the|our) a[ -](?:lot|side|wafers|batch|ones)\b(?! of)|\ba[ -]?lot(?= (?:first|before|goes|has|is|can|should|must|needs|after|next|last|then|over)\b)|\ba(?= first ?(?:$|[,.!;)]|"
     r"please|then|and))|\ba(?= (?:then|before|ahead of|over|after) (?:the )?llb)|(?<=(?:efore|after|.over|.then) )a(?= ?(?:$|[,.;!)]|please|today))", "lla"),
    (r"\b(?:wafers?|wfs?)[ -]*(?:no\.? ?|number |#)?0?(\d{1,2})\b(?! ?<UNIT>)|\bw ?0?(\d{1,2})\b|(?:#|\bnumber |\bno\. ?)0?(\d{1,2})\b(?! ?<UNIT>)", lambda m: f"w{m[1] or m[2] or m[3]}"),
    (r"\b(send|route|put|move) (\d{1,2}) (?=(?:to|in|into|on|through) (?:the )?pm\d)", r"\1 w\2 "),
    (r"\bw(\d+) ?(?:-|to|through) ?w?(\d{1,2})\b(?! ?<UNIT>)", lambda m: "+".join(f"w{i}" for i in range(int(m[1]), int(m[2]) + 1)))] + 3 * [  # lists of up to four names
    (r"\b(w\d+) ?(?:, ?and|,|and|&|/|\+(?!w)) ?(?:w ?)?0?(\d{1,2})\b(?! ?<UNIT>)", r"\1+w\2"), (r"\b(pm\d) ?, ?(pm\d ?(?:,|and|\+))", r"\1+\2"),
    (r"\b(pm\d) ?(?:, ?and|and|&|/|\+(?!p)|or|nor) ?(?:the )?(?:pm)?([123])\b(?! ?(?:<UNIT>|(?:is|has|goes|needs)\b))", r"\1+pm\2")] + [
    (r"\b(w\d+(?:\+w\d+)*) ?(?::|[=-]*>|=+|-+|\u2192) ?(pm\d)", r"\1 to \2"), (r"\b(pm\d) ?(?::|[=-]*>|=+|-+) ?(w\d)", r"use \1 for \2"), (r"\b(ll[ab]) ?> ?(ll[ab])", r"\1 before \2"),
    (r"\b(pm\d(?:\+pm\d)*|ll[ab]) ?(?::| -+|=) ?", r"\1 "),
    (r"\b(pm|ll|w)[\dab]+\W+(?:(?:no|wait|sorry|oops|er+|i|mean|meant|correction|scratch that|make that|actually|rather)\W+)+(?=\1[\dab])", ""),  # "PM2, sorry, PM3"
    (r"\bnot(?: to| in| into| on)? (pm|ll|w)[\dab]+,? but (?=(?:to |in |into |on )?\1)", ""), (r"(\bw\d.*pm\d),? (?:and )?(?:not|instead of|rather than)(?: to| in| into| on)? pm\d", r"\1"),
    (r"[\"*_~]|\b(?:the|please|just|really|new|any(?! ?(?:more|longer))|further|additional|extra|fully|finally|completely|currently|totally|all(?! clear)|also)\b", " "), (r"\s+", " ")]


@lru_cache(None)
def rx(pattern: str) -> re.Pattern:
    while tag := re.search(r"<([A-Z]+)>", pattern):
        pattern = pattern.replace(tag[0], BLOCKS[tag[1]])
    return re.compile(pattern)


def find(rule: str, txt: str) -> re.Match | None:
    return next(filter(None, (rx(p).search(txt) for p in RULES[rule])), None)


def fix_typo(word: str) -> str:
    swapped = [w for w in TARGETS if w[0] == word[0] and sorted(w) == sorted(word)]
    score, best = max((SequenceMatcher(None, word, w).ratio(), w) for w in TARGETS if len(w) > 4)
    return word if word in KNOWN else swapped[0] if swapped else best if score >= 0.86 else word


def normalise(text: str) -> str:
    s = re.sub(r"\bA(?= (?:first|before|then|goes|ahead|has|can wait|over|last|after|is (?:urgent|hot))\b)", "LL-A", text.replace("\u2019", "'")).lower()
    for pattern, new in SUBS:
        s = rx(pattern).sub(new, s)
    return s.strip()


def clock_time(clause: str, t: float) -> float | None:
    """The future clock second named in a clause; the end of a period ("until 600 s") does not count."""
    for m in rx(RULES["clock"][0]).finditer(clause):
        n = float(m["n"] or m["later"])
        relative = m["later"] or m["rel"] and not (m["rel"] == "after" and m["u"] != "tmin" and n > t)  # "after 500 s" is a clock time
        if (m["later"] or m["u"] or not relative and n >= 10) and (relative or n > t) and not find("clock_end", clause[:m.start()]):
            return t + n if relative else n
    return None


def parse_note(text: str, t: float) -> list[dict]:
    """Return the orders found in one note that was sent at clock time t (seconds)."""
    s, orders, last, unsafe_pms = normalise(text), {}, dict(pm="", w="", ll=""), set()
    named = lambda slot: re.findall(r"pm\d", slot if "pm" in (slot or "") else last["pm"] or (re.findall(r"pm\d", s) or [""])[0])
    add = lambda kind, target, **fields: orders.setdefault((kind, target), {"kind": kind, **fields})
    sticking, lamp, stuck_next = find("picking", s), None, None
    sentences = [x.strip() for x in re.split(r"(?<!\d)\.+|\.+(?!\d)|[!;\n]+|(?<=\?)", s) if x.strip(" ?")]
    for number, sentence in enumerate(sentences):
        ask = re.search(r"(?<!ok)(?<!okay)(?<!alright)(?<!thanks)(?<!yes)\?$", sentence)
        request = "please" in text.lower() or re.match(r"(?:(?:hey|hi|hello|ok|guys|team|and|so|morning)\W+)*(?:can|could|would|will|how about|why not|why do not)\b", sentence)
        stuck_if, stuck_next = stuck_next, ask and find("stuck", sentence) and not re.match(r"(?:is|are|was|did|do|does|has|have|any|how|why|what|which|who|where)\b", sentence)
        clauses, dead = [c.strip(" ,?") for c in re.split(SPLIT, sentence) if c.strip(" ,?")], ask and not request or find("wonder", sentence)
        for i, raw in enumerate(clauses):
            own = (re.findall(r"pm\d(?:\+pm\d)*", raw) or [""])[-1]
            clause = "it " + raw if not own and re.match(r"(?:is|are|now|back|can|may|must|should|will|goes|down|off ?line|available|ready|out of|closed)\b", raw) else raw
            stuck, cond, wafers = find("stuck", raw), find("condition", raw), re.search(r"\bw\d", raw)
            stuck_if = stuck_if or stuck and (cond or "stuck wafer" in raw)
            sticking, lamp = sticking or stuck, lamp or find("lamp", raw) or stuck and not cond  # after these, "it" is not a chamber
            careless = find("unsafe", raw) or rx("<DEVICE>").search(s) and find("careless", raw)
            unsafe_pms.update(named(own) if careless else ())
            blocked = cond and not stuck and not stuck_if  # "if PM2 fails, ...": drop this clause, and the rest too when it leads
            dead = dead or blocked and cond.start() < 12
            clause = "" if dead or blocked or careless or find("past", raw.split("until")[0]) else clause
            kind, count, told = None, int((find("count", clause) or [0, 0])[1]), find("told", clause) or stuck_if

            if sticking and count > 1 and told and not find("refused", clause):  # 1. wafers that stick
                kind, extra = "keep_trying", dict(picks=count)
            elif sticking and not re.search(r"\b(?:not|never) (?:give up|stop|leave|quit)", clause) and not find("done", clause.replace("done", "")) and (
                    find("once", clause) or count == 1 and told or (stuck_if or lamp) and find("leave", clause)):
                kind, extra = "no_retry", {}
            for pm in named(own) if kind else ():
                add(kind, pm, pm=pm.upper(), **extra)

            if clause and not wafers and not kind:  # 2. chambers; the start moment may stand in a neighbouring clause or sentence
                near = [c for c in clauses[max(0, i - 1):i] + clauses[i + 1:i + 3] if not re.search(r"\bw\d|ll[ab]", c) and set(re.findall(r"pm\d", c)) <= set(named(own))]
                near += [x for x in sentences[number + 1:number + 2] if re.match(r"(?:from|starting|that is|effective|as of|at|in|it starts|maintenance|we start|cleaning)\b", x)]
                near += sentences[max(0, number - 1):number] if re.search(r"\b(?:then|after|that point)\b", clause) else []
                near = [clause] + ([] if re.search(r"\b(?:now|immediately|right away|asap|at once)\b", clause) else near)
                when, banned = next(filter(None, (clock_time(c, t) for c in near)), None), []
                hit = None if find("released", clause) else find("avoid", clause)
                target = hit and (hit.groupdict().get("p2") or hit["p"])
                if hit and ("pm" in target or not stuck_if and not re.search(r"\b(?:put|send|move|place) (?:it|them|that)\b(?! (?:down|off|on hold))", clause)):
                    banned = named(target)
                elif (down := find("down", clause)) and ("pm" in down["p"] or not lamp):
                    banned = named(down["p"])
                elif (when or re.search(r"\b(?:now|about to)\b", clause)) and not find("done", clause) and (work := find("work", clause)) and "pm" in work["p"]:
                    banned = named(work["p"])
                elif not sticking and (only := find("only", clause)) and "pm" in only["p"]:
                    banned = [pm for pm in ("pm1", "pm2", "pm3") if pm not in only["p"]]
                elif not ask and (find("released", clause) or not find("not_yet", clause)) and (hit := find("use", clause)) and ("pm" in hit["p"] or not lamp):
                    for pm in named(hit["p"]):
                        add("use_again", pm, pm=pm.upper())
                for pm in banned:
                    order = add("avoid", pm, pm=pm.upper(), t_from=t, t_to=None)
                    order["t_from"] = max(order["t_from"], when or t)

            line = re.sub(r"\bfrom pm\d", "", clause)  # 3. wafer to chamber; "it has to run there" uses the names given before
            line = line if own or not last["pm"] else re.sub(r"\bthere\b", last["pm"], line)
            line = line if wafers or not last["w"] else re.sub(r"\b(?:it|this one|that one|(?:that |this )?wafer|them|they|those)\b", last["w"], line, count=1)
            if stuck or stuck_if or find("done", line) and not re.search(r"\b(?:want|needs?|must|should|has to|have to)\b", line):
                line = ""
            for m in (m for p in RULES["route"] for m in rx(p).finditer(line)):
                usable = find("route_verb", line[:m.end()]) and not find("route_block", line[:m.end()])
                for w in re.findall(r"\d+", m["w"]) if usable else ():
                    if int(w) < 12:
                        add("route", w, wafer=int(w), pm=m["p"].upper())

            line = "" if find("done", clause.replace("done", "")) else clause  # 4. which load lock first
            line = line if re.search(r"ll[ab]", line) else re.sub(r"\b(?:it|those|them|that one|that lot|these|there)\b", last["ll"] or "it", line)
            hit, wait = find("first", line) or find("pair", line), find("last", line)
            if clause and i == 0 and not hit and not wait and not find("past", sentence):  # "before you touch A, finish B"
                line, hit = sentence, find("pair", sentence)
            if (m := hit or wait) and not any(k == "first" for k, _ in orders) and not re.match(
                    r"(?:(?!ll[ab]).)*\b(?:not|no|never)\b(?! (?:start|touch|open|take|begin|run|use|load)\b.*\b(?:until|before)\b)", line):
                add("first", "", ll="LL-" + (m["l"][-1] if hit else "ab".replace(m["l"][-1], "")).upper())
            for name, token in (("pm", r"pm\d(?:\+pm\d)*"), ("w", r"\bw\d+(?:\+w\d+)*"), ("ll", r"ll[ab]")):
                last[name] = (re.findall(token, raw) or [last[name]])[-1]

    kinds = list(orders)
    for kind, target in kinds:  # contradictions inside one note: more picks beat one pick, a ban beats a release
        ban = orders.get(("avoid", target))
        if kind == "no_retry" and ("keep_trying", target) in orders or kind == "use_again" and (
                target in unsafe_pms or ban and not (ban["t_from"] > t and kinds.index((kind, target)) < kinds.index(("avoid", target)))):
            del orders[kind, target]
    return list(orders.values())
