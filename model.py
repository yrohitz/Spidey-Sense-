"""Pure multilingual reminder parsing and local scheduling. No network."""
from datetime import datetime,timedelta
import re,json,os,uuid,unicodedata
from pathlib import Path

HEROES=("Web Buddy",)
FLAGS=re.IGNORECASE
# Avoid Python's Unicode word boundaries inside Devanagari combining characters.
LEFT=r"(?<![\w\u0900-\u097F])"
RIGHT=r"(?![\w\u0900-\u097F])"
EN_NUM={
    "one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,
    "nine":9,"ten":10,"eleven":11,"twelve":12,"thirteen":13,"fourteen":14,
    "fifteen":15,"sixteen":16,"seventeen":17,"eighteen":18,"nineteen":19,
    "twenty":20,"thirty":30,"forty":40,"fifty":50,"sixty":60,"seventy":70,
    "eighty":80,"ninety":90
}
for tens,value in list(EN_NUM.items()):
    if value>=20 and value%10==0:
        for ones,one in list(EN_NUM.items()):
            if one<10:
                EN_NUM[f"{tens} {ones}"]=value+one
HI_NUM={
    "एक":1,"दो":2,"तीन":3,"चार":4,"पाँच":5,"पांच":5,"छह":6,"छः":6,
    "छ":6,"सात":7,"आठ":8,"नौ":9,"दस":10,"ग्यारह":11,"बारह":12,
    "तेरह":13,"चौदह":14,"पंद्रह":15,"पन्द्रह":15,"सोलह":16,"सत्रह":17,
    "अठारह":18,"उन्नीस":19,"बीस":20,"पच्चीस":25,"तीस":30,"पैंतीस":35,
    "चालीस":40,"पैंतालीस":45,"पचास":50,"पचपन":55,"साठ":60,
    "आधा":0.5,"आधे":0.5,"डेढ़":1.5,"ढाई":2.5,
    "ek":1,"do":2,"teen":3,"tin":3,"chaar":4,"char":4,"paanch":5,"panch":5,
    "chhah":6,"chhe":6,"che":6,"saat":7,"aath":8,"nau":9,"das":10,
    "gyarah":11,"gyaarah":11,"barah":12,"baarah":12,"terah":13,"chaudah":14,
    "pandrah":15,"solah":16,"satrah":17,"atharah":18,"unnis":19,"bees":20,
    "pachis":25,"pachees":25,"tees":30,"chalis":40,"pachas":50,"saath":60,
    "aadha":0.5,"aadhe":0.5,"dedh":1.5,"dhai":2.5
}
NUMS={**EN_NUM,**HI_NUM}
def alts_words(words):
    return "(?:"+"|".join(re.escape(w).replace(r"\ ",r"[\s-]+")
                            for w in sorted(words,key=len,reverse=True))+")"
NUM=rf"(?:\d+(?:\.\d+)?|{alts_words(NUMS)})"
UNIT=r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|सेकंड|सेकण्ड|सेकेण्ड|मिनटों|मिनट|मिनिट|घंटों|घंटे|घंटा|घण्टे|घण्टा|दिनों|दिन|sekand|minute|ghante|ghanta|din)"
AFTER=r"(?:later|after|के\s+बाद|बाद|में|के\s+अंदर|baad|bad|mein|me)"
RELATIVE=re.compile(
    LEFT+rf"(?:(?:in|after)\s+(?P<num1>{NUM})\s*(?P<unit1>{UNIT})|(?P<num2>{NUM})\s*(?P<unit2>{UNIT})\s+{AFTER})"+RIGHT,FLAGS
)
HALF_HOUR=re.compile(LEFT+r"(?:in|after)\s+half\s+an?\s+hour"+RIGHT,FLAGS)
REPEAT=re.compile(LEFT+r"(?:every\s+day|daily|every\s+morning|every\s+evening|हर\s+(?:सुबह|शाम|दोपहर|रात)|har\s+(?:subah|shaam|sham|dopahar|raat)|हर\s+दिन|हर\s+रोज़?|रोज़ाना|रोजाना|रोज़|रोज|प्रतिदिन|har\s+din|rozana|roz)"+RIGHT,FLAGS)
DAY=alts_words(["today","tomorrow","आज","कल","aaj","kal"])
DAY_RE=re.compile(LEFT+DAY+RIGHT,FLAGS)
PART=alts_words(["in the morning","in the afternoon","in the evening","at night",
                 "morning","afternoon","evening","night","सुबह","सवेरे","दोपहर",
                 "शाम","रात","subah","savere","savera","dopahar","shaam","sham","raat"])
PART_MORNING={"in the morning","morning","सुबह","सवेरे","subah","savere","savera"}
AMPM=r"(?:a\.?\s*m\.?|p\.?\s*m\.?)"
CLOCK_HOUR=rf"(?:\d{{1,2}}|{alts_words(k for k,v in NUMS.items() if 0<v<24 and int(v)==v)})"
CLOCK=re.compile(
    LEFT+rf"(?:(?P<part_pre>{PART})(?:\s+(?:को|ko))?\s+)?(?:(?P<at>at)\s+)?(?P<hour>{CLOCK_HOUR})(?:\s*:\s*(?P<minute>\d{{1,2}}))?(?:\s*(?P<amp>{AMPM}))?(?:\s+(?P<baje>बजे|baje))?(?:\s+(?P<part_post>{PART}))?"+RIGHT,FLAGS
)
SPECIAL=re.compile(LEFT+rf"(?:(?P<part>{PART})(?:\s+(?:को|ko))?\s+)?(?P<special>साढ़े|साढ़े|सवा|पौने|saadhe|sadhe|sava|sawa|paune)\s+(?P<hour>{CLOCK_HOUR})\s*(?:बजे|baje)"+RIGHT,FLAGS)
# Native Hindi speech-to-text often spells clock minutes rather than using a colon.
CLOCK_WORDS=re.compile(LEFT+rf"(?:(?P<part_pre>{PART})(?:\s+(?:को|ko))?\s+)?(?P<hour>{CLOCK_HOUR})\s+(?:बजकर|बज\s*के|बजे|bajkar|baj\s+ke|baje)\s+(?P<minute>{NUM})\s*(?:मिनट|minute|minutes|min)(?:\s+(?P<part_post>{PART}))?"+RIGHT,FLAGS)
TRIM=r"[\s,;:\-–—.?!।]+"
PREFIX=re.compile(r"^(?:please\s+|कृपया\s+|प्लीज़\s+|प्लीज\s+|pls\s+|hey\s+hero\s+|हे\s+हीरो\s+)*(?:set\s+(?:a\s+)?reminder(?:\s+(?:to|for))?|remind\s+me(?:\s+to)?|याद\s+दिला(?:ओ|ना|\s+दो|\s+देना)(?:\s+कि)?|yaad\s+dila(?:o|na|\s+do|\s+dena)(?:\s+ki)?|मुझे\s+(?:याद\s+दिला(?:ओ|ना|ना\s+है|\s+देना)|रिमाइंड\s+करो|रिमाइंडर\s+लगाओ)(?:\s+कि)?|mujhe\s+(?:yaad\s+dila(?:o|na|\s+dena)|remind\s+karo)(?:\s+ki)?|मुझे|मेरे\s+लिए|mujhe|mere\s+liye)(?:\s+|$)",FLAGS)
SUFFIX=re.compile(r"(?:\s+|^)(?:(?:की|का|के\s+लिए|ko|ki|ka|ke\s+liye)\s+)?(?:याद\s+दिला(?:ओ|ना|ना\s+है|\s+दो|\s+देना|\s+दीजिए)|याद\s+करा(?:ओ|ना|\s+देना)|रिमाइंड\s+करो|रिमाइंडर\s+(?:लगाओ|लगा\s+दो|सेट\s+करो|सेट\s+करना)|yaad\s+dila(?:o|na|\s+do|\s+dena)|remind\s+karo|reminder\s+(?:set\s+karo|laga(?:o|\s+do))|remind\s+me)(?:\s+please|\s+प्लीज़|\s+प्लीज)?$",FLAGS)
ERROR="Include a task and a clear time. Example: drink water in 10 minutes / 10 मिनट बाद पानी पीना याद दिलाना / कल शाम 7 बजे पढ़ाई।"
def normalize(command):
    raw=unicodedata.normalize("NFKC",str(command))
    raw="".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in raw)
    return re.sub(r"\s+"," ",raw).strip(" \t.!?।")
def number(s):
    s=re.sub(r"[\s-]+"," ",s.casefold()).strip()
    if s in NUMS:return NUMS[s]
    return float(s) if "." in s else int(s)
def clean_task(raw):
    task=re.sub(r"\s+"," ",raw).strip(" ,;:-–—.!?।")
    previous=None
    while task!=previous:
        previous=task
        task=PREFIX.sub("",task).strip()
        task=SUFFIX.sub("",task).strip()
        task=re.sub(r"^(?:to\s+|कि\s+|ki\s+)","",task,flags=FLAGS).strip()
    return task.strip(" ,;:-–—.!?।")
def without(text,span):
    return (text[:span[0]]+" "+text[span[1]:]).strip()
def day_offset(day):
    if not day:return None
    return 1 if day.casefold() in {"tomorrow","कल","kal"} else 0
def hour24(hour,amp,part,minute):
    if hour>23 or minute>59 or hour<0 or minute<0:
        raise ValueError("Invalid time. समय सही लिखें।")
    if amp:
        if not 1<=hour<=12:raise ValueError("Use 1–12 with AM/PM.")
        return hour%12+(12 if amp.casefold().startswith("p") else 0)
    if part:
        part=part.casefold()
        if not 1<=hour<=12:raise ValueError("Use 1–12 with morning/evening or a 24-hour time without it.")
        if part in PART_MORNING:return hour%12
        # 'रात 12 बजे' / '12 at night' refers to midnight.
        if part in {"at night","night","रात","raat"}:return 0 if hour==12 else (hour if hour<=5 else hour+12)
        return hour%12+12
    return hour

def parse_command(command,now=None):
    now=now or datetime.now()
    raw=normalize(command)
    if not raw:raise ValueError(ERROR)
    repeat="Daily" if REPEAT.search(raw) else "Once"
    # Preserve time-of-day in "every morning" and "every evening".
    raw=re.sub(LEFT+r"(?:every|हर|har)\s+(morning|evening|सुबह|शाम|दोपहर|रात|subah|shaam|sham|dopahar|raat)"+RIGHT,r"\1",raw,flags=FLAGS) if repeat=="Daily" else raw
    raw=REPEAT.sub(" ",raw).strip()
    unsupported=LEFT+r"(?:next\s+(?:week|month|year)|on\s+(?:mon(?:day)?|tue(?:sday)?|wed(?:nesday)?|thu(?:rsday)?|fri(?:day)?|sat(?:urday)?|sun(?:day)?)|अगले?\s+(?:हफ्ते|सप्ताह|महीने|साल)|परसों|parson|\d{4}-\d{2}-\d{2})"+RIGHT
    if re.search(unsupported,raw,FLAGS):
        raise ValueError("For a date or weekday, select it manually in the reminder form.")
    rels=list(RELATIVE.finditer(raw));half=list(HALF_HOUR.finditer(raw))
    if len(rels)+len(half)>1:raise ValueError("Please use one reminder time at a time.")
    if rels or half:
        if half:m=half[0];seconds=1800
        else:
            m=rels[0];val=number(m.group("num1") or m.group("num2"));unit=(m.group("unit1") or m.group("unit2")).casefold()
            scale=1 if unit.startswith(("s","से")) else 60 if unit.startswith(("m","मि")) else 3600 if unit.startswith(("h","घ","gh")) else 86400
            seconds=val*scale
        if seconds<1 or seconds>366*86400:raise ValueError("Choose a delay between 1 second and 366 days.")
        residue=without(raw,m.span())
        if any(x.group("amp") or x.group("baje") or x.group("minute") or x.group("at") for x in CLOCK.finditer(residue)):
            raise ValueError("Use one reminder time, either a delay or a clock time.")
        task=clean_task(residue)
        due=now+timedelta(seconds=seconds)
    else:
        # Match exactly one clear clock phrase; a bare title number must never set a time.
        special=list(SPECIAL.finditer(raw))
        native=list(CLOCK_WORDS.finditer(raw))
        # Explicit word-form minutes override overlapping simple clock matches.
        matches=[]
        for m in CLOCK.finditer(raw):
            if any(m.start()<s.end() and s.start()<m.end() for s in special+native):continue
            if any(m.group(k) for k in ("at","minute","amp","baje","part_pre","part_post")):matches.append(m)
        if len(special)+len(native)+len(matches)!=1:raise ValueError(ERROR if not (special or native or matches) else "Please use one reminder time at a time.")
        m=(special or native or matches)[0]
        hour=int(number(m.group("hour")))
        if special:
            word=m.group("special").casefold()
            part=m.group("part")
            if word in {"साढ़े","साढ़े","saadhe","sadhe"}:minute=30
            elif word in {"सवा","sava","sawa"}:minute=15
            else:
                minute=45;hour=12 if hour==1 else hour-1
            # Avoid guessing AM/PM in spoken Hindi.
            if not part and hour<13:raise ValueError("Add सुबह or शाम to specify AM or PM.")
            hour=hour24(hour,None,part,minute)
        else:
            minute_value=number(m.group("minute") or "0")
            if minute_value!=int(minute_value):raise ValueError("Minutes must be a whole number.")
            minute=int(minute_value)
            part=m.group("part_pre") or m.group("part_post")
            amp=m.group("amp") if not native else None
            if not part and not amp and not m.group("minute") and 1<=hour<=12:
                raise ValueError("Add AM or PM (सुबह / शाम), or use a 24-hour time like 07:00.")
            hour=hour24(hour,amp,part,minute)
        residue=without(raw,m.span())
        # 'tomorrow' / 'कल' can be placed before or after the time or at the start.
        # Do not remove possessive words such as tomorrow's.
        days=[x for x in DAY_RE.finditer(residue) if not residue[x.end():].startswith(("'", "’")) and not re.match(r"\s+(?:का|की|के)"+RIGHT,residue[x.end():])]
        if len(days)>1:raise ValueError("Choose one day for the reminder.")
        day=day_offset(days[0].group()) if days else None
        if days:residue=without(residue,days[0].span())
        task=clean_task(residue)
        due=now.replace(hour=hour,minute=minute,second=0,microsecond=0)
        if day==1:due+=timedelta(days=1)
        elif due<=now:
            if day==0:raise ValueError("That time has already passed today. आज का यह समय निकल चुका है।")
            due+=timedelta(days=1)
    if not task:raise ValueError("Add a task to remind you about. काम भी लिखें।")
    return task,due,repeat
def new_task(title,due,hero,repeat):
    return {'id':uuid.uuid4().hex,'title':title.strip(),'due':due.isoformat(timespec='seconds'),'anchor':due.isoformat(timespec='seconds'),'hero':hero,'repeat':repeat}
def next_daily(anchor,now):
    a=datetime.fromisoformat(anchor)
    d=now.replace(hour=a.hour,minute=a.minute,second=a.second,microsecond=0)
    if d<=now:d+=timedelta(days=1)
    return d
def finish(state,task,now,snooze=None):
    if snooze:
        task['due']=(now+timedelta(minutes=snooze)).isoformat(timespec='seconds')
    else:
        state['history'].insert(0,{'title':task['title'],'at':now.isoformat(timespec='seconds')})
        state['history']=state['history'][:300]
        if task['repeat']=='Daily':
            task['due']=next_daily(task['anchor'],now).isoformat(timespec='seconds')
        else: state['tasks']=[t for t in state['tasks'] if t['id']!=task['id']]
def ready(state,now):
    return sorted((t for t in state['tasks'] if datetime.fromisoformat(t['due'])<=now),key=lambda t:t['due'])
def save(path,state):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(state,ensure_ascii=False,indent=2),encoding='utf-8'); os.replace(tmp,path)
def load(path):
    if not path.exists():return {'tasks':[],'history':[],'hero':'Web Buddy','voice':True}
    return json.loads(path.read_text(encoding='utf-8'))
