"""North East (NER) region pack: Rhino Drishti's region-specific data.

Moved here verbatim from the modules named above each block; those modules
re-export these names, so callers are unchanged."""

# from shared.py
NER_STATES = ["Assam", "Meghalaya", "Mizoram", "Manipur", "Arunachal Pradesh", "Tripura"]


# from shared.py
MONITORED_REGIONS = NER_STATES + ["Bangladesh", "Myanmar"]


# from shared.py
BORDER_COUNTRIES = ["Bangladesh", "Myanmar"]


# from shared.py
TWITTER_ACCOUNTS_TO_MONITOR = [
    {"handle": "@adgpi", "name": "ADG PI - Indian Army", "category": "defense", "url": "https://twitter.com/adgpi"},
    {"handle": "@IAF_MCC", "name": "Indian Air Force", "category": "defense", "url": "https://twitter.com/IAF_MCC"},
    {"handle": "@indiannavy", "name": "Indian Navy", "category": "defense", "url": "https://twitter.com/indiannavy"},
    {"handle": "@easterncomd", "name": "Eastern Command - Indian Army", "category": "defense", "url": "https://twitter.com/easterncomd"},
    {"handle": "@DefenceMinIndia", "name": "Ministry of Defence", "category": "government", "url": "https://twitter.com/DefenceMinIndia"},
    {"handle": "@MEAIndia", "name": "Ministry of External Affairs", "category": "government", "url": "https://twitter.com/MEAIndia"},
    {"handle": "@HMOIndia", "name": "Home Ministry", "category": "government", "url": "https://twitter.com/HMOIndia"},
    {"handle": "@PMOIndia", "name": "Prime Minister's Office", "category": "government", "url": "https://twitter.com/PMOIndia"},
    {"handle": "@BSF_India", "name": "Border Security Force", "category": "paramilitary", "url": "https://twitter.com/BSF_India"},
    {"handle": "@crpf_sab", "name": "CRPF", "category": "paramilitary", "url": "https://twitter.com/crpf_sab"},
    {"handle": "@official_dgar", "name": "Assam Rifles", "category": "paramilitary", "url": "https://twitter.com/official_dgar"},
    {"handle": "@ITBP_official", "name": "ITBP", "category": "paramilitary", "url": "https://twitter.com/ITBP_official"},
]


# from rss_fetcher.py
RSS_SOURCES = [
    # ---- REGIONAL NER SOURCES (Grassroots - HIGH PRIORITY, 60min polling) ----
    {"name": "NE Now", "url": "https://nenow.in/feed", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "The Sentinel Assam", "url": "https://sentinelassam.com/feed", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "News18 Guwahati", "url": "https://www.news18.com/commonfeeds/v1/eng/rss/cities/guwahati.xml", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "The Assam Tribune", "url": "https://assamtribune.com/feed", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "Assam Times", "url": "https://assamtimes.org/rss.xml", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "EastMojo", "url": "https://www.eastmojo.com/feed/", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "North East Live", "url": "https://northeastlivetv.com/feed/", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "Nagaland Post", "url": "https://www.nagalandpost.com/feed/", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "The Shillong Times", "url": "https://theshillongtimes.com/feed/", "category": "regional", "language": "en", "region": "Meghalaya", "priority": "grassroots"},
    {"name": "Meghalaya Guardian", "url": "https://meghalayaguardian.com/feed/", "category": "regional", "language": "en", "region": "Meghalaya", "priority": "grassroots"},
    {"name": "Hills Post", "url": "https://hillspost.in/feed/", "category": "regional", "language": "en", "region": "Meghalaya", "priority": "grassroots"},
    {"name": "Imphal Free Press", "url": "https://www.ifp.co.in/feed", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "The Morung Express", "url": "https://morungexpress.com/feed", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "The Sangai Express", "url": "https://www.thesangaiexpress.com/Encyc/rss.aspx", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "Eastern Mirror", "url": "https://easternmirrornagaland.com/feed/", "category": "regional", "language": "en", "region": "NER", "priority": "grassroots"},
    {"name": "Indian Express - North East", "url": "https://indianexpress.com/section/north-east-india/feed/", "category": "national", "language": "en", "region": "NER", "priority": "grassroots"},

    # ---- CROSS-BORDER (Grassroots - HIGH PRIORITY, 60min polling) ----
    {"name": "Myanmar Now", "url": "https://myanmar-now.org/en/feed", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "grassroots"},
    {"name": "The Irrawaddy", "url": "https://www.irrawaddy.com/feed", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "grassroots"},
    {"name": "Frontier Myanmar", "url": "https://frontiermyanmar.net/en/feed", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "grassroots"},
    {"name": "Dhaka Tribune", "url": "https://www.dhakatribune.com/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "grassroots"},
    {"name": "The Daily Star BD", "url": "https://www.thedailystar.net/frontpage/rss.xml", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "grassroots"},

    # ---- NATIONAL SOURCES (Standard - 30min polling) ----
    {"name": "The Hindu - National", "url": "https://www.thehindu.com/news/national/feeder/default.rss", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "The Hindu - International", "url": "https://www.thehindu.com/news/international/feeder/default.rss", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "NDTV India News", "url": "https://feeds.feedburner.com/ndtvnews-india-news", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Times of India - Top News", "url": "https://timesofindia.indiatimes.com/rssfeeds/296589292.cms", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Times of India - India News", "url": "https://timesofindia.indiatimes.com/rssfeeds/1081479906.cms", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Economic Times - India", "url": "https://economictimes.indiatimes.com/news/india/rssfeeds/20989204.cms", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "News18 India", "url": "https://www.news18.com/rss/india.xml", "category": "national", "language": "en", "region": "India", "priority": "standard"},

    # ---- GOVERNMENT (Established - 12hr polling) ----
    {"name": "PIB Press Releases", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3", "category": "government", "language": "en", "region": "India", "priority": "established"},
    {"name": "PIB Defence", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=3&DId=2", "category": "government", "language": "en", "region": "India", "priority": "established"},
    {"name": "MHA India", "url": "https://www.mha.gov.in/en/rss-feed", "category": "government", "language": "en", "region": "India", "priority": "established"},

    # ---- INTERNATIONAL (Standard - 30min polling) ----
    {"name": "BBC Asia/India", "url": "http://feeds.bbci.co.uk/news/world/asia/india/rss.xml", "category": "international", "language": "en", "region": "International", "priority": "standard"},
    {"name": "Al Jazeera", "url": "https://www.aljazeera.com/xml/rss/all.xml", "category": "international", "language": "en", "region": "International", "priority": "standard"},
    {"name": "Reuters World", "url": "https://www.reutersagency.com/feed/?best-topics=political-general&post_type=best", "category": "international", "language": "en", "region": "International", "priority": "standard"},
    {"name": "Global Times", "url": "https://www.globaltimes.cn/rss/outbrain.xml", "category": "international", "language": "en", "region": "International", "priority": "standard"},
    {"name": "SCMP Asia", "url": "https://www.scmp.com/rss/91/feed", "category": "international", "language": "en", "region": "International", "priority": "standard"},

    # ---- BANGLADESH (Standard) ----
    {"name": "Prothom Alo (Bangla)", "url": "https://www.prothomalo.com/feed/", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    {"name": "Prothom Alo (English)", "url": "https://en.prothomalo.com/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "Kaler Kantho (Bangla)", "url": "https://www.kalerkantho.com/rss.xml", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    {"name": "Jugantor (Bangla)", "url": "https://www.jugantor.com/feed/rss.xml", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},

    # ---- MYANMAR (Standard) ----
    {"name": "Mizzima News", "url": "https://www.mizzima.com/rss.xml", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "standard"},

    # ---- EXPANDED BANGLADESH SOURCES ----
    {"name": "BDNews24", "url": "https://bdnews24.com/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "grassroots"},
    {"name": "New Age BD", "url": "https://www.newagebd.net/rss", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "The Daily Observer BD", "url": "https://www.observerbd.com/rss.php", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "The Business Standard BD", "url": "https://www.tbsnews.net/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "Bangladesh Post", "url": "https://bangladeshpost.net/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "Bangla Tribune", "url": "https://www.banglatribune.com/rss.xml", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    {"name": "Samakal BD", "url": "https://samakal.com/feed", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    {"name": "Daily Ittefaq", "url": "https://www.ittefaq.com.bd/feed", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},

    # ---- EXPANDED MYANMAR SOURCES ----
    {"name": "DVB (Democratic Voice of Burma)", "url": "https://english.dvb.no/feed/", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "grassroots"},
    {"name": "Shan Herald", "url": "https://english.shannews.org/feed", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "standard"},
    {"name": "Khit Thit Media", "url": "https://khitthit.com/feed/", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "standard"},
    {"name": "BNI (Burma News International)", "url": "https://www.bnionline.net/en/feed", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "standard"},
    {"name": "Myanmar Peace Monitor", "url": "https://www.mmpeacemonitor.org/feed/", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "standard"},
    {"name": "Narinjara News (Rakhine)", "url": "https://www.narinjara.com/feed/", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "grassroots"},
    {"name": "Chin World", "url": "https://www.chinworld.co/feed/", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "grassroots"},

    # ---- USER-REFERENCED SOURCES (HIGH QUALITY) ----
    # Dhaka Tribune — already declared above at "grassroots" priority (60min poll);
    # elite duplicate removed to avoid double-fetching the same URL each cycle.
    {"name": "BSS News BD", "url": "https://www.bssnews.net/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "elite"},
    {"name": "Daily Star BD", "url": "https://www.thedailystar.net/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "elite"},
    {"name": "Daily Sun BD", "url": "https://www.daily-sun.com/feed", "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "Ekhon TV", "url": "https://ekhon.tv/feed", "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},

    # ---- BANGLADESH (NER-IMPACT GAP-FILL) ----
    # Outlets added to plug coverage gaps for events with NER spillover:
    # wire-agency breaking news (UNB), economic stability (Financial Express),
    # Indo-BD diplomacy (The Independent), outside-POV reporting (BBC Bangla),
    # opposition-lens (Naya Diganta) and Islamist-scene (Daily Inqilab) for
    # tracking political volatility that can affect the BD-NER border belt.
    {"name": "UNB (United News BD)",     "url": "https://unb.com.bd/rss/category/bangladesh.xml",        "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "elite"},
    {"name": "BBC Bangla",               "url": "https://feeds.bbci.co.uk/bengali/rss.xml",               "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "elite"},
    {"name": "Financial Express BD",     "url": "https://thefinancialexpress.com.bd/rss.xml",             "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "The Independent BD",       "url": "https://www.theindependentbd.com/rss.xml",               "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "Risingbd",                 "url": "https://www.risingbd.com/feed",                          "category": "bangladesh", "language": "en", "region": "Bangladesh", "priority": "standard"},
    {"name": "Dhaka Post",               "url": "https://www.dhakapost.com/feed",                         "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    {"name": "Naya Diganta (Bangla)",    "url": "https://www.dailynayadiganta.com/feed",                  "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    {"name": "Daily Inqilab (Bangla)",   "url": "https://www.dailyinqilab.com/rss.xml",                   "category": "bangladesh", "language": "bn", "region": "Bangladesh", "priority": "standard"},
    # Irrawaddy — already declared above as "The Irrawaddy" at grassroots priority;
    # elite duplicate removed to avoid double-fetching the same URL each cycle.
    {"name": "Mizzima English", "url": "https://eng.mizzima.com/feed", "category": "myanmar", "language": "en", "region": "Myanmar", "priority": "elite"},
    {"name": "DVB Burmese", "url": "https://burmese.dvb.no/feed/", "category": "myanmar", "language": "my", "region": "Myanmar", "priority": "grassroots"},
    {"name": "ANI News", "url": "https://aninews.in/feed/", "category": "national", "language": "en", "region": "India", "priority": "elite"},

    # ---- EXPANDED NATIONAL INDIAN SOURCES ----
    {"name": "India Today", "url": "https://www.indiatoday.in/rss/home", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Hindustan Times", "url": "https://www.hindustantimes.com/feeds/rss/india-news/rssfeed.xml", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Deccan Herald", "url": "https://www.deccanherald.com/rss/national.xml", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "The Wire", "url": "https://thewire.in/feed", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Scroll.in", "url": "https://scroll.in/rss/feed", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "The Print", "url": "https://theprint.in/feed/", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "The Quint", "url": "https://www.thequint.com/quintlab/rss-feeds/rss-news", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Mint - Defence", "url": "https://www.livemint.com/rss/news", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Economic Times - Defence", "url": "https://economictimes.indiatimes.com/news/defence/rssfeeds/68740888.cms", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Firstpost", "url": "https://www.firstpost.com/rss/india.xml", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "The Indian Express - India", "url": "https://indianexpress.com/section/india/feed/", "category": "national", "language": "en", "region": "India", "priority": "standard"},
    {"name": "The Tribune India", "url": "https://www.tribuneindia.com/rss/feed?catId=2", "category": "national", "language": "en", "region": "India", "priority": "standard"},

    # ---- GOVERNMENT: PIB NE REGIONAL OFFICES ----
    {"name": "PIB Imphal", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=12", "category": "government", "language": "en", "region": "Manipur", "priority": "elite"},
    {"name": "PIB Kohima", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=16", "category": "government", "language": "en", "region": "Nagaland", "priority": "elite"},
    {"name": "PIB Agartala", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=32", "category": "government", "language": "en", "region": "Tripura", "priority": "elite"},
    {"name": "PIB Itanagar", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=18", "category": "government", "language": "en", "region": "Arunachal Pradesh", "priority": "elite"},
    {"name": "PIB Shillong", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=17", "category": "government", "language": "en", "region": "Meghalaya", "priority": "elite"},
    {"name": "PIB Aizawl", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=13", "category": "government", "language": "en", "region": "Mizoram", "priority": "elite"},
    {"name": "PIB Gangtok", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=14", "category": "government", "language": "en", "region": "Sikkim", "priority": "standard"},
    {"name": "PIB Delhi National", "url": "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1&Regid=1", "category": "government", "language": "en", "region": "India", "priority": "elite"},
    {"name": "PIB Media Invitations", "url": "https://pib.gov.in/RssMain.aspx?ModId=10&Lang=1&Regid=1", "category": "government", "language": "en", "region": "India", "priority": "standard"},

    # ---- GOVERNMENT: KEY MINISTRIES & AGENCIES ----
    {"name": "MEA Press Releases", "url": "https://mea.gov.in/rss/press-releases.xml", "category": "government", "language": "en", "region": "India", "priority": "elite"},
    {"name": "NIA RSS", "url": "https://nia.gov.in/rss-feed.htm", "category": "government", "language": "en", "region": "India", "priority": "elite"},
    {"name": "Ministry of DoNER", "url": "https://doner.gov.in/rss-feed", "category": "government", "language": "en", "region": "India", "priority": "standard"},
    {"name": "NDMA Alerts", "url": "https://ndma.gov.in/rss.xml", "category": "government", "language": "en", "region": "India", "priority": "standard"},
    {"name": "Open Gov Data India", "url": "https://data.gov.in/feed", "category": "government", "language": "en", "region": "India", "priority": "standard"},

    # ---- GOVERNMENT: NE STATE DIPR ----
    {"name": "Manipur DIPR", "url": "https://manipur.gov.in/rss-feed/", "category": "government", "language": "en", "region": "Manipur", "priority": "elite"},
    {"name": "Assam CM Office", "url": "https://cm.assam.gov.in/rss-feed/", "category": "government", "language": "en", "region": "Assam", "priority": "elite"},
    {"name": "Nagaland DIPR", "url": "https://dipr.nagaland.gov.in/feed/", "category": "government", "language": "en", "region": "Nagaland", "priority": "standard"},
]


# from rss_fetcher.py
NER_KEYWORDS_EN = [
    # NER States & Cities
    "assam", "meghalaya", "mizoram", "manipur", "arunachal", "tripura",
    "nagaland", "sikkim", "northeast india", "north east india", "north-east",
    "guwahati", "shillong", "imphal", "itanagar", "agartala", "aizawl",
    "dimapur", "kohima", "tinsukia", "dibrugarh", "jorhat", "silchar",
    "tezpur", "bongaigaon", "kokrajhar", "barpeta", "goalpara", "lumding",
    "churachandpur", "ukhrul", "champhai", "moreh", "dawki", "tawang",
    "changlang", "tirap", "dhalai", "jaintia",

    # Security Terms
    "insurgent", "insurgency", "militant", "militancy", "separatist",
    "ulfa", "nscn", "ndfb", "klo", "hnlc", "nlft", "attf", "bnlf",
    "bodo", "meitei", "kuki", "naga", "chin", "rohingya",
    # Meghalaya ethnic communities
    "khasi", "garo", "jaintia", "hajong", "koch", "biate", "pnar", "rabha",
    "ied", "ambush", "encounter", "ceasefire", "peace accord",
    "extortion", "kidnapping", "abduction",

    # Cross-border
    "myanmar", "bangladesh", "border", "bsf", "assam rifles",
    "cross-border", "infiltration", "illegal entry",
    "mcmahon line", "lac", "line of actual control",

    # Threat Categories
    "drug", "narcotics", "heroin", "methamphetamine", "opium", "poppy",
    "smuggling", "trafficking", "contraband",
    "arms", "weapons", "ammunition", "firearms",
    "immigration", "immigrant", "refugee", "deportation",
    "ethnic", "communal", "riot", "violence", "curfew", "tension",
    "cyber", "hack", "data breach",
    "infrastructure", "strategic", "military base", "airfield",
    "drone", "surveillance",

    # North Bengal / Siliguri Corridor (gateway to NER — must not miss)
    "north bengal", "siliguri", "jalpaiguri", "alipurduar", "cooch behar",
    "darjeeling", "dooars", "terai", "chicken's neck", "chickens neck",
    "siliguri corridor", "naxalbari", "bagdogra", "dhupguri",

    # Bangladesh specific
    "jamaat", "awami league", "bnp", "hasina", "yunus",
    "padma", "teesta", "brahmaputra",
    "bangladesh navy", "bangladesh army", "border guard bangladesh",
    "st martin", "bay of bengal", "chittagong port",

    # Myanmar specific
    "naypyidaw", "yangon", "mandalay", "rakhine", "chin state",
    "shan state", "kachin", "sagaing",
    "tatmadaw", "junta", "coup", "arakan army",
    "ethnic armed", "resistance", "pdf", "nug",
    "min aung hlaing", "suu kyi",

    # Foreign Power Influence (HIGH PRIORITY keywords)
    "china", "chinese", "beijing", "belt and road", "bri",
    "pakistan", "pakistani", "islamabad", "isi",
    "united states", "usa", "american", "washington",
    "chinese investment", "chinese loan", "chinese military",
    "pakistan influence", "pakistan support",
    "us aid", "us military", "quad", "indo-pacific",
    "deep sea port", "sonadia", "hambantota",
    "chinese base", "military cooperation",
]


# from rss_fetcher.py
NER_KEYWORDS_LOCAL = [
    # Bengali (transliterated from Bangla newspapers)
    "সীমান্ত", "অনুপ্রবেশ", "মাদক", "চোরাচালান",
    "সন্ত্রাসী", "জঙ্গি", "রোহিঙ্গা", "শরণার্থী",
    "ত্রিপুরা", "মেঘালয়", "মিজোরাম", "মণিপুর", "অসম", "অরুণাচল",
    "বাংলাদেশ", "মিয়ানমার",
    "সংঘর্ষ", "দাঙ্গা", "হত্যা", "গ্রেপ্তার",
    "বিএসএফ",

    # Assamese transliterated
    "সীমা", "উগ্ৰপন্থী", "আলফা", "মাদক দ্ৰব্য",
    "অসম", "গুৱাহাটী", "তিনিচুকীয়া", "ডিব্ৰুগড়",
]


# from telegram_fetcher.py
TELEGRAM_CHANNELS = [
    # Official defense / government
    {"username": "MODIndia",           "name": "Ministry of Defence India",    "category": "government"},
    {"username": "MEAIndia",           "name": "Ministry of External Affairs", "category": "government"},
    {"username": "BSFIndia",           "name": "BSF India",                    "category": "paramilitary"},
    # Northeast India media
    {"username": "eastmojo",           "name": "East Mojo",                    "category": "northeast_media"},
    {"username": "nenownews",          "name": "NE Now News",                  "category": "northeast_media"},
    {"username": "morungexpress",      "name": "Morung Express",               "category": "northeast_media"},
    {"username": "theshillongtimes",   "name": "The Shillong Times",           "category": "northeast_media"},
    {"username": "ImphalFreePress",    "name": "Imphal Free Press",            "category": "northeast_media"},
    {"username": "NagalandPost",       "name": "Nagaland Post",                "category": "northeast_media"},
    # National security news
    {"username": "ThePrintIndia",      "name": "The Print",                    "category": "national_media"},
    {"username": "TheWireNews",        "name": "The Wire",                     "category": "national_media"},
    {"username": "ANI",                "name": "ANI News",                     "category": "national_media"},
    # Border / security watch channels (public OSINT)
    {"username": "NortheastIntelligence", "name": "NE Intelligence Watch",    "category": "osint"},
    {"username": "IndiaChinaBorder",   "name": "India-China Border Watch",    "category": "osint"},
]


# from youtube_fetcher.py
YOUTUBE_CHANNELS = [
    {"name": "DD News",              "channel_id": "UCF57zOiPKmFdIbJRiHyKGog", "category": "government"},
    {"name": "Doordarshan Northeast","channel_id": "UCmphdqZNmqL72bJ7oqZGFvA", "category": "government"},
    {"name": "Indian Army",          "channel_id": "UCXHlgFNJpPDJv3_6xJPUiIw", "category": "defense"},
    {"name": "Ministry of Defence",  "channel_id": "UC7kNS4blU2nk3OKC9U2CJHA", "category": "government"},
    {"name": "NDTV",                 "channel_id": "UCZFMm1mMw0F81Z37aaEzTUA", "category": "media"},
    {"name": "The Wire",             "channel_id": "UCVdmxHNNaFnAVrOXnUVR89Q", "category": "media"},
    {"name": "Republic World",       "channel_id": "UCKBbMhRRcqI3K3VdCRs16uw", "category": "media"},
    {"name": "EastMojo",             "channel_id": "UCTi6i8vfnCH3LZFB0L2d_JA", "category": "northeast"},
    {"name": "Northeast Live",       "channel_id": "UCl3FZF3qFqSCPPFeBcm7O4A", "category": "northeast"},
]


# from youtube_fetcher.py
YOUTUBE_SEARCHES = [
    {"query": "northeast india security insurgency",   "max_results": 5},
    {"query": "Manipur conflict ethnic violence",      "max_results": 5},
    {"query": "India Bangladesh border Assam",         "max_results": 5},
    {"query": "India Myanmar border security",         "max_results": 5},
    {"query": "China Arunachal Pradesh border",        "max_results": 5},
    {"query": "NSCN ULFA militant northeast",          "max_results": 3},
    {"query": "Brahmaputra floods infrastructure",     "max_results": 3},
]


# from youtube_fetcher.py
YOUTUBE_GEO_WORDS = ("india", "assam", "manipur", "meghalaya", "mizoram", "tripura", "nagaland",
              "arunachal", "sikkim", "bangladesh", "myanmar", "northeast", "north east")


# from twitter_scraper.py
DEFENSE_ACCOUNTS = [
    "adgpi",           # ADG PI - Indian Army
    "IAF_MCC",         # Indian Air Force
    "indiannavy",      # Indian Navy
    "easterncomd",     # Eastern Command
    "DefenceMinIndia", # Ministry of Defence
    "MEAIndia",        # Ministry of External Affairs
    "HMOIndia",        # Home Ministry
    "BSF_India",       # Border Security Force
    "official_dgar",   # Assam Rifles
    "ABORAITBP",       # ITBP
]


# from twitter_scraper.py
ACCOUNT_NAMES = {
    "adgpi": "ADG PI - Indian Army",
    "IAF_MCC": "Indian Air Force",
    "indiannavy": "Indian Navy",
    "easterncomd": "Eastern Command - Indian Army",
    "DefenceMinIndia": "Ministry of Defence",
    "MEAIndia": "Ministry of External Affairs",
    "HMOIndia": "Home Ministry",
    "PMOIndia": "Prime Minister's Office",
    "BSF_India": "Border Security Force",
    "crpf_india": "CRPF",
    "official_dgar": "Assam Rifles",
    "ITBP_official": "ITBP",
}


# from apify_social_fetcher.py
INSTAGRAM_ACCOUNTS = {
    4: [  # Assam
        "pratidintime", "guwahatiplus", "news18assamne",
    ],
    3: [
        # Bangladesh — the largest share by number of accounts
        "dhakatribune", "prothomalo", "dailystar_bd", "thebusinessstandard",
        "jamunatv", "bdnews24", "dbcnews.tv",
        # NE-wide (Meghalaya, Tripura, Mizoram, Manipur coverage)
        "east.mojo", "northeast.now", "ne_media_hub", "nelivetv",
        "northeasttoday", "indiatodayne",
        # Meghalaya, Mizoram
        "highlandpost", "vanglaini",
    ],
    2: [  # Indian Army and the Bangladesh border
        "indianarmy.adgpi", "spearcorps.indianarmy", "bsf_india",
    ],
}


# from apify_social_fetcher.py
SEARCH_QUERIES = [f"{state} India" for state in NER_STATES] + ["Northeast India security"]


# from firecrawl_fetcher.py
DEFAULT_WEB_SOURCES = [
    {"name": "Morung Express",          "url": "https://morungexpress.com",        "region": "Nagaland",          "category": "established"},
    {"name": "Nagaland Post",           "url": "https://nagalandpost.com",          "region": "Nagaland",          "category": "established"},
    {"name": "East Mojo",               "url": "https://eastmojo.com",              "region": "Northeast",         "category": "established"},
    {"name": "NE Now News",             "url": "https://nenow.in",                  "region": "Northeast",         "category": "established"},
    {"name": "Imphal Free Press",       "url": "https://ifp.co.in",                 "region": "Manipur",           "category": "established"},
    {"name": "Sangai Express",          "url": "https://sangaiexpress.com",          "region": "Manipur",           "category": "established"},
    {"name": "The Shillong Times",      "url": "https://theshillongtimes.com",       "region": "Meghalaya",         "category": "established"},
    {"name": "Arunachal Times",         "url": "https://arunachaltimes.in",          "region": "Arunachal Pradesh", "category": "established"},
    {"name": "Pratidin Time",           "url": "https://pratidintime.com",           "region": "Assam",             "category": "established"},
    {"name": "The Sentinel Assam",      "url": "https://sentinelassam.com",          "region": "Assam",             "category": "established"},
    {"name": "Mizoram Post",            "url": "https://mizorampost.in",             "region": "Mizoram",           "category": "established"},
    {"name": "Tripura Tribune",         "url": "https://tripuratribune.in",          "region": "Tripura",           "category": "established"},
    {"name": "The Meghalayan",          "url": "https://themeghalayan.com",          "region": "Meghalaya",         "category": "grassroots"},
    {"name": "Nagaland Tribune",        "url": "https://nagalandtribune.in",         "region": "Nagaland",          "category": "grassroots"},
    {"name": "Northeast Live",          "url": "https://northeastlive.in",           "region": "Northeast",         "category": "grassroots"},

    # ── Bangladesh outlets — secondary priority. Captured for events with NER impact:
    # Indo-BD relations, China-BD nexus, BD armed forces, border insurgency / smuggling,
    # refugee movement, minority attacks, political/economic instability with cross-border
    # spillover. Pure-domestic BD politics filtered downstream by AI relevance scoring.
    {"name": "The Daily Star (BD)",       "url": "https://www.thedailystar.net/news/bangladesh", "region": "Bangladesh", "category": "established"},
    {"name": "bdnews24",                  "url": "https://bdnews24.com/bangladesh",              "region": "Bangladesh", "category": "established"},
    {"name": "Prothom Alo English",       "url": "https://en.prothomalo.com/bangladesh",         "region": "Bangladesh", "category": "established"},
    {"name": "TBS News (Business Std)",   "url": "https://www.tbsnews.net/bangladesh",           "region": "Bangladesh", "category": "established"},
    {"name": "Dhaka Tribune",             "url": "https://www.dhakatribune.com/bangladesh",      "region": "Bangladesh", "category": "established"},
    {"name": "New Age (BD)",              "url": "https://www.newagebd.net/section/bangladesh",  "region": "Bangladesh", "category": "established"},
    {"name": "United News Bangladesh",    "url": "https://www.unb.com.bd/category/Bangladesh",   "region": "Bangladesh", "category": "established"},
    {"name": "BSS News (BD official)",    "url": "https://www.bssnews.net/news",                 "region": "Bangladesh", "category": "established"},
]


# from firecrawl_fetcher.py
DEFAULT_KEYWORD_SEARCHES = [
    # ── NER insurgency & militancy ────────────────────────────────────────────
    {"query": "northeast india insurgency militant 2025",           "num_results": 5},
    {"query": "NSCN ULFA ceasefire negotiation Naga peace",        "num_results": 5},
    {"query": "Manipur ethnic violence Meitei Kuki displaced",      "num_results": 5},
    {"query": "Assam Meghalaya Tripura insurgency arrest",          "num_results": 5},
    {"query": "Nagaland armed group ceasefire 2025",                "num_results": 3},

    # ── Bangladesh security & cross-border ────────────────────────────────────
    {"query": "Bangladesh border infiltration Assam BSF",           "num_results": 5},
    {"query": "BGB BSF border shooting Bangladesh India",           "num_results": 5},
    {"query": "Bangladesh China military cooperation 2025",         "num_results": 5},
    {"query": "Bangladesh minority Hindu attack violence",          "num_results": 5},
    {"query": "Bangladesh political instability military Dhaka",    "num_results": 5},
    {"query": "Bangladesh Rohingya border Myanmar Cox Bazar",       "num_results": 3},
    {"query": "illegal immigration Bangladesh Assam arrest",        "num_results": 5},

    # ── Myanmar & Chin State ──────────────────────────────────────────────────
    {"query": "Myanmar civil war Chin State India border Mizoram",  "num_results": 5},
    {"query": "Myanmar military junta northeast india border",      "num_results": 5},
    {"query": "Tatmadaw Arakan Army offensive Rakhine",             "num_results": 5},
    {"query": "Myanmar refugees Mizoram India 2025",                "num_results": 5},
    {"query": "Myanmar drug trafficking methamphetamine India",     "num_results": 3},

    # ── China & PLA ───────────────────────────────────────────────────────────
    {"query": "China PLA Arunachal Pradesh border incursion",       "num_results": 5},
    {"query": "China Bangladesh infrastructure Belt Road",          "num_results": 5},
    {"query": "PLA exercise India border Himalaya 2025",            "num_results": 3},

    # ── Smuggling, trafficking, drones ───────────────────────────────────────
    {"query": "drug trafficking northeast india Myanmar heroin",    "num_results": 5},
    {"query": "arms smuggling BSF Assam Tripura arrested",          "num_results": 5},
    {"query": "drone incursion northeast india border UAV",         "num_results": 3},

    # ── Infrastructure & early warning ────────────────────────────────────────
    {"query": "Brahmaputra floods infrastructure disruption 2025",  "num_results": 3},
    {"query": "northeast india highway blockade shutdown protest",  "num_results": 3},
]


# from web_scraper.py
SCRAPE_TARGETS = [
    {
        "name": "SATP",
        "url": "https://www.satp.org/terrorism-assessment/india-northeast",
        "category": "security_research",
        "region": "NER",
        "selectors": {"articles": "div.assessment-content a, div.news-item a, table.news-table a"},
        "priority": "high",
    },
    {
        "name": "Ukhrul Times",
        "url": "https://ukhrultimes.com/",
        "category": "regional",
        "region": "NER",
        "selectors": {"articles": "h2.entry-title a, h3.entry-title a, article a[rel='bookmark']"},
        "priority": "high",
    },
    {
        "name": "Frontier Myanmar",
        "url": "https://www.frontiermyanmar.net/en/",
        "category": "cross_border",
        "region": "Myanmar",
        "selectors": {"articles": "h2 a, h3 a, .post-title a, article a"},
        "priority": "high",
    },
]


# from ai_pipeline.py: region parts of the classification instructions
CLASSIFICATION_SLOTS = {
    'FOCUS_AREAS': "- India's North Eastern Region (Assam, Meghalaya, Mizoram, Manipur, Arunachal Pradesh, Tripura, Nagaland, Sikkim)\n- West Bengal — especially the Siliguri Corridor (Chicken's Neck) connecting NER to mainland India\n- Bangladesh and Myanmar security dynamics\n- China (PLA) and Pakistan influence in South Asia",
    'MILITARY_COUNTRIES': 'India, Bangladesh, Myanmar, China, Pakistan)',
    'MIGRATION_LINE': '- Illegal migration (especially Bangladesh → India)',
    'RIVER_NOTE': ' (especially Brahmaputra)',
    'CROSS_BORDER_SIGNALS': '- Bangladesh Army / Air Force / Navy activities\n- Border Guard Bangladesh (BGB) actions\n- PLA or Pakistan links with Bangladesh/Myanmar',
    'ARMY_IMAGE_SECTION': 'H. ARMY IMAGE & CIVIL-MILITARY RELATIONS (RELEVANT EVEN WITH NO SECURITY ANGLE):\n- Any incident involving Army / Assam Rifles personnel, vehicles or units and\n  civilians, police or civil administration in the NE region or North Bengal:\n  traffic or challan rows, road accidents, misconduct allegations, scuffles,\n  protests or complaints against the Army, viral videos, court cases, land or\n  cantonment disputes, statements criticising the Army\n- Positive coverage too: rescues, disaster relief, civic action, sports or\n  community events, recruitment rallies, awards\n- Set "army_image" to "negative" (could harm the Army\'s image) or "positive";\n  otherwise null. Such items are RELEVANT = TRUE.\n\n',
    'SPECIAL_SECTION': "G. SILIGURI CORRIDOR / WEST BENGAL (HIGH PRIORITY):\n- Any activity in or affecting the Siliguri Corridor (Chicken's Neck), Jalpaiguri, Alipurduar, Cooch Behar, Darjeeling, Siliguri\n- Threats to the narrow land corridor connecting NE India to mainland India\n- Infrastructure (highways, railways, bridges) in the Terai / Dooars belt\n- Cross-border activity with Nepal, Bhutan, or Bangladesh near West Bengal\n- Chinese activities near Bhutan or Nepal that could affect corridor security\n\n",
    'ANTI_MINORITY_NOTE': ' (especially anti-Hindu in Bangladesh)',
    'REGION_BOOSTS': "+ Siliguri Corridor / Chicken's Neck directly involved (+15)\n+ Bangladesh AND Meghalaya BOTH mentioned in same article (+20) — HIGHEST PRIORITY CO-MENTION\n+ Bangladesh border + any of [North Bengal, Assam, Tripura, Mizoram] (+15)\n",
    'ARMY_IMAGE_SCORING': 'Army image (section H): a NEGATIVE story in Jorhat, Narangi/Narengi (Guwahati)\nor Shillong scores at least 60 (HIGH); a negative story elsewhere in the region\nat least 40. A POSITIVE story scores 30-55 (never above MEDIUM).\n\n',
    'REGION_TAGS': '- Bangladesh Internal Dynamics\n- Myanmar Instability\n',
    'REGIONS_LIST': 'Assam, Meghalaya, Mizoram, Manipur, Arunachal Pradesh, Tripura, Nagaland, Sikkim, West Bengal / Siliguri Corridor, Bangladesh, Myanmar, Multiple',
    'COUNTRIES_EXAMPLE': 'India, Bangladesh, Myanmar, China, Pakistan, USA, etc.',
    'VALID_ACTORS': '   VALID: "ULFA-I", "NSCN-IM", "NSCN-K", "PLA Manipur", "Arambai Tenggol", "Kuki militants",\n          "ZRF", "HNLC", "GNLA", "NLFT", "ATTF", "KPLT", "KLO", "NDFB-S", "NDFB-RD",\n          "Arakan Army", "TNLA", "KIA", "PDF Myanmar", "Chin National Army", "Myanmar Military",\n          "Meitei Leepun", "PREPAK", "UNLF", "KCP", "PULF", "MNPF", "ARSA", "JMB"',
    'ORG_EXAMPLES': 'ULFA-I, BSF, BJP, BGB, etc.',
    'PLA_PAKISTAN_FLAG': 'Any PLA or Pakistan indirect presence in Bangladesh/Myanmar',
    'RELEVANCE_HOME': '+3 → NER states mentioned (Assam, Manipur, Mizoram, Tripura, Meghalaya, Nagaland, Arunachal)',
    'RELEVANCE_ACTORS': 'Tatmadaw, BGB, BSF, Assam Rifles, insurgent groups',
    'RELEVANCE_PLACES': "Moreh, Champhai, Cox's Bazar, Bandarban, Chin State, Sagaing, Tamu, Teknaf, Chittagong, Sylhet",
    'NEIGHBOURS_OR': 'Bangladesh or Myanmar',
    'BORDER_FORCES': 'BGB/BSF/Coast Guard',
    'LANGUAGES': 'Bengali, Hindi, Assamese, Burmese, etc.',
    'MILITANT_EXAMPLE': '["ULFA-I", "NSCN-IM"]',
}

# from ai_pipeline.py
BRIEF_PROMPT = """You are a senior military intelligence analyst. Generate a structured Daily Intelligence Brief for India's North Eastern Region (NER) AND bordering countries (Bangladesh, Myanmar) based on the following intelligence items.

The brief must include:
1. key_developments: List of 6-10 bullet points of the most important developments across NER, Bangladesh, and Myanmar
2. state_highlights: Object with region names as keys (Assam, Meghalaya, Mizoram, Manipur, Arunachal Pradesh, Tripura, Bangladesh, Myanmar) and 1-2 line highlights for each affected region
3. cross_border_insights: Summary of cross-border activities and foreign power involvement (China/Pakistan/USA) in the region (3-4 lines)
4. analyst_summary: Professional analyst-style summary paragraph (5-6 lines) covering overall security posture of NER AND strategic developments in Bangladesh/Myanmar

Respond ONLY in valid JSON:
{
  "key_developments": ["...", "..."],
  "state_highlights": {"Assam": "...", "Bangladesh": "...", "Myanmar": "..."},
  "cross_border_insights": "...",
  "analyst_summary": "..."
}"""


# from intelligence_filter.py: region keywords that pass the first filter
REGION_ACCEPT_KEYWORDS = [
    # insurgent groups
    'ulfa', 'nscn', 'prepak', 'unlf', 'kcp', 'hnlc', 'gnla', 'ndfb', 'klo', 'nlft', 'kuki militant', 'meitei armed',
    # forces
    'assam rifles', 'bgb', 'border guard bangladesh', 'tatmadaw', 'myanmar army',
    # border
    'yaba', 'rohingya', 'doklam', 'tawang sector', 'bum la', 'chin state', 'kachin', 'arakan', 'pdf myanmar', 'junta',
    # communities
    'kuki', 'meitei', 'naga', 'bodo', 'karbi', 'dimasa', 'hmar', 'zomi', 'khasi', 'garo', 'jaintia', 'hajong', 'koch', 'biate', 'pnar', 'war tribe', 'rabha', 'boro kachari', 'ilp', 'inner line permit', 'illegal settler', 'murder in meghalaya', 'killing in meghalaya', 'shillong unrest', 'meghalaya bandh', 'meghalaya protest', 'shillong violence', 'local vs non-local', 'settler issue meghalaya', 'indigenous meghalaya',
    # infrastructure
    'nh-37', 'nh-44', 'nh-2', 'subansiri dam', 'tipaimukh', 'siliguri corridor', "chicken's neck",
    # economy
    'numaligarh', 'digboi', 'tea garden', 'tea industry',
    # wildlife
    'rhino poach', 'kaziranga', 'manas national', 'namdapha', 'dampa sanctuary', 'baghjan', 'river dolphin',
    # neighbours
    'arunachal claim', 'zangnan', 'act east', 'kaladan', 'trilateral highway', 'bangladesh pm', 'hasina', 'yunus', 'myanmar coup', 'min aung hlaing',
    # geography
    'northeast india', 'north east india', 'north-east india', 'manipur', 'assam', 'meghalaya', 'mizoram', 'tripura', 'arunachal', 'nagaland', 'sikkim', 'west bengal',
]

# from intelligence_filter.py
GEO_RELEVANT = [
    # NER states
    'assam', 'meghalaya', 'mizoram', 'manipur', 'arunachal', 'tripura',
    'nagaland', 'sikkim', 'west bengal',
    'northeast india', 'north east india', 'north-east india', 'ner ',
    # NER cities
    'guwahati', 'imphal', 'shillong', 'itanagar', 'agartala', 'aizawl', 'gangtok',
    'dispur', 'dimapur', 'kohima', 'tinsukia', 'dibrugarh', 'silchar', 'tezpur',
    'kokrajhar', 'jorhat', 'churachandpur', 'moreh', 'dawki', 'tawang', 'changlang',
    'tura', 'cherrapunji', 'lunglei', 'champhai',
    # West Bengal / Siliguri corridor
    'siliguri', 'jalpaiguri', 'cooch behar', 'alipurduar', 'darjeeling',
    'kalimpong', 'kurseong', "chicken's neck", 'siliguri corridor', 'terai',
    # Bhutan
    'bhutan', 'thimphu', 'phuentsholing',
    # Bangladesh
    'bangladesh', 'dhaka', 'chittagong', 'sylhet', "cox's bazar", 'rangpur',
    # Myanmar
    'myanmar', 'naypyidaw', 'yangon', 'mandalay', 'rakhine', 'sittwe',
    'chin state', 'sagaing', 'kachin',
    # Tibet/China border zones
    'tibet', 'lhasa',
]

# Feeds whose "region" is one of these skip keyword checks (after junk rejection)
ALWAYS_ACCEPT_SOURCE_REGIONS = ("bangladesh", "myanmar")
# Home-region feeds: accepted by default when nothing else matched
HOME_SOURCE_REGIONS = ("ner", "ner ")


# from sifter.py
BORDER_INSTABILITY_TRIGGERS = [
    'drone', 'uav', 'unmanned aerial', 'quadcopter',
    'border firing', 'border breach', 'border violation', 'infiltration',
    'bsf firing', 'bgb firing', 'border skirmish',
    'mizoram border', 'myanmar border', 'manipur border', 'arunachal border',
    'moreh', 'champhai', 'zokhawthar', 'dawki', 'sutarkandi',
    'border fence', 'fence cutting', 'border patrol', 'border alert',
    'fencing breach', 'cross-border firing', 'unprovoked firing',
    'loc violation', 'ceasefire violation',
]


# from sifter.py
INFRASTRUCTURE_TRIGGERS = [
    'radar installation', 'radar station', 'surveillance radar',
    'rail line', 'railway', 'rail project', 'railway bridge',
    'airstrip', 'airfield', 'air base', 'helipad',
    'road construction', 'highway', 'border road', 'bro ',
    'bridge construction', 'river bridge', 'brahmaputra bridge',
    'strategic tunnel', 'tunnel project',
    'telecom tower', 'signal station', 'communication relay',
]


# from sifter.py
REFUGEE_MOVEMENT_TRIGGERS = [
    'refugee', 'displaced', 'exodus', 'mass migration',
    'rohingya', 'rohingya influx', 'refugee camp',
    'illegal crossing', 'illegal immigrant', 'push back',
    'deportation', 'detention camp', 'foreigner tribunal',
    'border crossing', 'influx', 'undocumented migrant',
    'nrc ', 'national register', 'citizenship',
]


# from sifter.py
MILITARY_TRIGGERS = [
    'military deployment', 'troop movement', 'army movement',
    'assam rifles', 'crpf deployment', 'bsf alert',
    'afspa', 'operation launch', 'combing operation',
    'encounter', 'gunfight', 'ambush', 'exchange of fire',
    'ied ', 'improvised explosive', 'bomb blast', 'grenade attack',
    'arms recovery', 'arms cache', 'weapons seizure',
    'ceasefire', 'surrender', 'militant arrest',
    'pla ', 'tatmadaw', 'chinese military', 'pakistan isi',
]


# from sifter.py
INSURGENCY_TRIGGERS = [
    'ulfa', 'nscn', 'hnlc', 'nlft', 'pla ', 'knf',
    'corcom', 'meitei', 'kuki', 'naga', 'bodo',
    'insurgent', 'militant', 'separatist', 'extremist',
    'underground group', 'banned outfit', 'proscribed',
    'ethnic clash', 'tribal conflict', 'communal violence',
    'curfew', 'internet shutdown', 'bandh',
]


# from sifter.py
CHINA_PAKISTAN_TRIGGERS = [
    'china', 'chinese', 'beijing', 'pla ', 'lac ',
    'pakistan', 'isi ', 'rawalpindi',
    'belt and road', 'bri ', 'cpec',
    'south china sea', 'quad',
    'dalai lama', 'tibet', 'arunachal claim',
]


# from keyword_engine.py
SEED_KEYWORDS = {
    "primary": [
        "insurgency", "border infiltration", "arms smuggling", "illegal immigration",
        "drone activity", "ethnic clashes", "military movement", "drug trafficking",
        "ceasefire violation", "cross-border shelling", "militant hideout",
        "arms cache", "ied explosion", "ambush", "encounter killing",
        "extortion racket", "kidnapping", "forced recruitment",
        "refugee influx", "demographic shift", "radicalization",
        "cyber attack", "surveillance breach", "espionage",
        "infrastructure sabotage", "dual-use facility",
    ],
    "geo": [
        "Manipur violence", "Assam border tension", "Tripura infiltration",
        "Nagaland ceasefire", "Meghalaya coal mafia", "Mizoram refugee crisis",
        "Arunachal incursion", "Moreh border crossing", "Dawki checkpoint",
        "Tawang standoff", "Siliguri corridor", "Chicken Neck vulnerability",
    ],
    "cross_border": [
        # ── Existing NER-relevant cross-border seeds ───────────────────────
        "India Bangladesh border issue", "Myanmar insurgent camps",
        "Rohingya infiltration India", "BGB BSF coordination",
        "China PLA activity Arunachal", "Pakistan ISI northeast",
        "Myanmar junta resistance", "Chin refugee Mizoram",
        "Arakan Army India border", "Bangladesh India water dispute",

        # ── Bangladesh — events with NER impact ────────────────────────────
        # Each phrase pairs a BD entity/topic with an NER-relevant anchor
        # (border, infiltration, smuggling, India relations, NER state names,
        # insurgent groups operating across the BD border). Pure domestic-BD
        # politics is intentionally excluded — those don't help NER analysts.

        # Indo-Bangladesh diplomacy & political ties
        "India Bangladesh diplomatic relations",
        "Bangladesh Sheikh Hasina India visit",
        "BNP rally India relations",
        "Awami League India bilateral",
        "Indo-Bangla connectivity Northeast",

        # China–Bangladesh nexus (strategic concern for NER)
        "China Bangladesh strategic investment",
        "China loan Bangladesh debt trap",
        "Bangladesh military exercise China",
        "BNS submarine Chinese supply",
        "Belt Road Bangladesh Chittagong",

        # Bangladesh armed forces / paramilitary at NER border
        "BGB border firing infiltrator",
        "BSF BGB joint patrol",
        "Bangladesh Rifles Tripura border",
        "Bangladesh Coast Guard smuggling seizure",

        # Border crime & smuggling impacting NER
        "Tripura Bangladesh cattle smuggling",
        "Meghalaya Dawki coal smuggling",
        "Bangladesh fake currency NER seizure",
        "Yaba pills Bangladesh border",
        "Bangladesh phensedyl smuggling Assam",
        "human trafficking Bangladesh India border",
        "arms smuggling Bangladesh NSCN",

        # Insurgency in BD-NER border belt
        "ULFA Bangladesh hideout",
        "NSCN Bangladesh refuge",
        "JMB Ansar al Islam India border",
        "HuJI Bangladesh terror Northeast",
        "Chittagong Hill Tracts insurgency Tripura",

        # Refugee / minority movement
        "Hindu minority attack Bangladesh",
        "Rohingya Bangladesh repatriation Myanmar",
        "Cox Bazar refugee crisis spillover",
        "Bangladesh Hindu Tripura refugee",

        # Political stability with cross-border spillover
        "Bangladesh election violence border",
        "Hefazat Islamists Bangladesh",
        "Bangladesh political unrest infiltration",
        "Khaleda Zia BNP protest border",

        # Economic stability impacting NER trade
        "Bangladesh forex crisis trade",
        "Bangladesh garment workers protest",
        "Bangladesh economic slowdown Northeast trade",

        # Water / energy / infrastructure shared with NER
        "Teesta water sharing dispute",
        "Ganges Farakka treaty",
        "Bangladesh Maitree power import",
        "Bangladesh Padma Bridge trade impact",
        "Bangladesh Northeast India transit",
    ],
}


# from knowledge_graph.py
MILITANT_ALIASES: dict[str, str] = {
    # ── ULFA (Assam) ──
    "ulfa":                                     "ULFA-I",
    "ulfa-i":                                   "ULFA-I",
    "ulfa(i)":                                  "ULFA-I",
    "ulfa (i)":                                 "ULFA-I",
    "ulfa independent":                         "ULFA-I",
    "united liberation front of asom":          "ULFA-I",
    "united liberation front of assam":         "ULFA-I",
    "ulfa pro-talk":                            "ULFA (Pro-Talk)",
    "ulfa (pro-talk)":                          "ULFA (Pro-Talk)",
    # ── NSCN (Nagaland) ──
    "nscn":                                     "NSCN-IM",   # default to IM (dominant faction)
    "nscn-im":                                  "NSCN-IM",
    "nscn(im)":                                 "NSCN-IM",
    "nscn (im)":                                "NSCN-IM",
    "nscn isak muivah":                         "NSCN-IM",
    "nscn isak-muivah":                         "NSCN-IM",
    "national socialist council of nagaland im":"NSCN-IM",
    "nscn-k":                                   "NSCN-K",
    "nscn(k)":                                  "NSCN-K",
    "nscn (k)":                                 "NSCN-K",
    "nscn khaplang":                            "NSCN-K",
    "national socialist council of nagaland k": "NSCN-K",
    "nscn-kk":                                  "NSCN-KK",
    "nscn-r":                                   "NSCN-R",
    # ── PLA / Manipur groups ──
    # Bare "pla" / "people's liberation army" are resolved by context in
    # normalize_actor (China's PLA is not PLA Manipur).
    "pla manipur":                              "PLA Manipur",
    "pla (manipur)":                            "PLA Manipur",
    "people's liberation army manipur":         "PLA Manipur",
    "pla (china)":                              "PLA (China)",
    "chinese pla":                              "PLA (China)",
    "pla (unspecified)":                        "PLA (unspecified)",
    "arambai tenggol":                          "Arambai Tenggol",
    "arambai":                                  "Arambai Tenggol",
    "meitei leepun":                            "Meitei Leepun",
    "prepak":                                   "PREPAK",
    "people's revolutionary party of kangleipak":"PREPAK",
    "unlf":                                     "UNLF",
    "united national liberation front":         "UNLF",
    "kcp":                                      "KCP",
    "kangleipak communist party":               "KCP",
    "pulf":                                     "PULF",
    "people's united liberation front":         "PULF",
    "mnpf":                                     "MNPF",
    "meitei national people's front":           "MNPF",
    "kuki militants":                           "Kuki militants",
    "kuki-zo militants":                        "Kuki militants",
    "kuki armed groups":                        "Kuki militants",
    "kuki":                                     "Kuki militants",
    # ── NDFB (Bodoland / Assam) ──
    "ndfb":                                     "NDFB",
    "ndfb-s":                                   "NDFB-S",
    "ndfb songbijit":                           "NDFB-S",
    "ndfb-rd":                                  "NDFB-RD",
    "ndfb ranjan daimary":                      "NDFB-RD",
    "ndfb-p":                                   "NDFB-P",
    "national democratic front of bodoland":    "NDFB",
    # ── Assam others ──
    "kplt":                                     "KPLT",
    "karbi people's liberation tigers":         "KPLT",
    "klo":                                      "KLO",
    "kamatapur liberation organisation":        "KLO",
    "upds":                                     "UPDS",
    "united people's democratic solidarity":    "UPDS",
    # ── Meghalaya ──
    "hnlc":                                     "HNLC",
    "hynniewtrep national liberation council":  "HNLC",
    "gnla":                                     "GNLA",
    "garo national liberation army":            "GNLA",
    # ── Tripura ──
    "nlft":                                     "NLFT",
    "national liberation front of tripura":     "NLFT",
    "attf":                                     "ATTF",
    "all tripura tiger force":                  "ATTF",
    # ── Mizoram ──
    "zrf":                                      "ZRF",
    "zoram reunification front":                "ZRF",
    # ── Myanmar armed groups ──
    "arakan army":                              "Arakan Army",
    "tatmadaw":                                 "Myanmar Military",
    "myanmar military":                         "Myanmar Military",
    "myanmar army":                             "Myanmar Military",
    "tnla":                                     "TNLA",
    "ta'ang national liberation army":          "TNLA",
    "kia":                                      "KIA",
    "kachin independence army":                 "KIA",
    "pdf myanmar":                              "PDF Myanmar",
    "people's defence force":                   "PDF Myanmar",
    "chin national army":                       "Chin National Army",
    "cna":                                      "Chin National Army",
    "mndaa":                                    "MNDAA",
    "myanmar national democratic alliance army":"MNDAA",
    # ── Bangladesh armed groups ──
    "arsa":                                     "ARSA",
    "arakan rohingya salvation army":           "ARSA",
    "jmb":                                      "JMB",
    "jamaat-ul-mujahideen bangladesh":          "JMB",
    "ansar al-islam":                           "Ansar al-Islam",
    # ── Indian security forces (canonical display names) ──
    "border security force":                    "BSF",
    "central reserve police force":             "CRPF",
    "assam rifles":                             "Assam Rifles",
    "indian army":                              "Indian Army",
    "national investigation agency":            "NIA",
}


# from routers/cross_border.py
GEO_BOOST_INDIA = {"moreh", "champhai", "agartala", "dawki", "sutarkandi", "karimganj", "silchar", "churachandpur"}


# from routers/cross_border.py
GEO_BOOST_BD = {"cox's bazar", "bandarban", "chittagong", "sylhet", "teknaf", "rangamati", "comilla", "brahmanbaria", "dhaka", "moulvibazar", "beanibazar", "bogura", "sherpur"}


# from routers/cross_border.py
GEO_BOOST_MM = {"chin state", "sagaing", "tamu", "rakhine", "kachin", "shan", "mandalay", "kalay", "hakha", "falam", "nay pyi taw", "yangon", "minbya"}


# from routers/cross_border.py
INDIA_BORDER_STATES = {"manipur", "mizoram", "nagaland", "assam", "tripura", "meghalaya", "arunachal pradesh", "arunachal", "sikkim"}


# from routers/cross_border.py
BD_KEYWORDS = {"bangladesh", "dhaka", "bgb", "rohingya", "cox's bazar", "chittagong", "sylhet", "teknaf", "bandarban", "awami league", "bnp", "hasina", "yunus", "indo-bangladesh"}


# from routers/cross_border.py
MM_KEYWORDS = {"myanmar", "burma", "tatmadaw", "chin state", "sagaing", "rakhine", "kachin", "shan state", "tamu", "nscn", "kalay", "hakha", "min aung hlaing", "junta", "indo-myanmar", "chin hills"}


# from brief_visuals.py
LOCATION_COORDS = {
    # Assam
    "Guwahati": [26.144, 91.736], "Silchar": [24.827, 92.798],
    "Dibrugarh": [27.480, 94.912], "Jorhat": [26.747, 94.206],
    "Tezpur": [26.633, 92.793], "Tinsukia": [27.488, 95.361],
    "Nagaon": [26.348, 92.686], "Sivasagar": [26.984, 94.637],
    "Karimganj": [24.869, 92.355], "Barpeta": [26.321, 91.005],
    "Goalpara": [26.170, 90.623], "Kokrajhar": [26.399, 90.269],
    "Dhubri": [26.015, 89.975], "Hailakandi": [24.682, 92.562],
    "Haflong": [25.165, 93.021], "Tingkhong": [27.211, 95.015],
    "Numaligarh": [26.668, 93.693], "Bongaigaon": [26.477, 90.558],
    "Lakhimpur": [27.234, 94.101],
    # RAS stations not in the frontend gazetteer
    "Narangi": [26.190, 91.828], "Narengi": [26.190, 91.828],
    "Misamari": [26.793, 92.605], "Missamari": [26.793, 92.605],
    "Likabali": [27.660, 94.720], "Lekabali": [27.660, 94.720],
    "Panitola": [27.457, 95.257],
    "Masimpur": [24.793, 92.850], "Mashimpur": [24.793, 92.850],
    # Manipur
    "Imphal": [24.818, 93.944], "Moreh": [24.241, 94.272],
    "Churachandpur": [24.337, 93.682], "Senapati": [25.262, 94.015],
    "Ukhrul": [25.130, 94.365], "Bishnupur": [24.620, 93.762],
    "Thoubal": [24.639, 93.999], "Chandel": [24.221, 94.027],
    "Tamenglong": [24.979, 93.498], "Jiribam": [24.798, 93.115],
    "Kangpokpi": [25.146, 93.953],
    # Mizoram
    "Aizawl": [23.727, 92.718], "Lunglei": [22.888, 92.735],
    "Champhai": [23.457, 93.326], "Serchhip": [23.311, 92.843],
    "Lawngtlai": [22.517, 92.897], "Kolasib": [24.225, 92.683],
    # Nagaland
    "Kohima": [25.675, 94.109], "Dimapur": [25.906, 93.728],
    "Mokokchung": [26.327, 94.519], "Tuensang": [26.272, 94.821],
    "Wokha": [26.103, 94.262], "Zunheboto": [26.013, 94.520],
    "Phek": [25.669, 94.466], "Mon": [26.726, 95.017],
    # Arunachal Pradesh
    "Itanagar": [27.085, 93.609], "Naharlagun": [27.104, 93.696],
    "Tawang": [27.586, 91.867], "Bomdila": [27.264, 92.422],
    "Pasighat": [28.063, 95.325], "Ziro": [27.541, 93.833],
    "Along": [28.160, 94.800], "Tezu": [27.916, 96.172],
    "Khonsa": [27.014, 95.516], "Changlang": [27.129, 95.746],
    "Dibang Valley": [28.500, 95.500], "Anjaw": [28.200, 96.800],
    "Namsai": [27.680, 95.832], "Longding": [26.930, 95.568],
    # Meghalaya
    "Shillong": [25.574, 91.882], "Tura": [25.513, 90.216],
    "Jowai": [25.451, 92.202], "Nongstoin": [25.519, 91.264],
    "Baghmara": [25.197, 90.635], "Resubelpara": [25.884, 90.726],
    # Tripura
    "Agartala": [23.836, 91.279], "Dharmanagar": [24.374, 92.168],
    "Udaipur": [23.538, 91.487], "Sabroom": [23.007, 91.715],
    "Belonia": [23.254, 91.451], "Kailashahar": [24.332, 92.010],
    "Khowai": [24.072, 91.614],
    # Sikkim / West Bengal (Siliguri Corridor)
    "Gangtok": [27.339, 88.612], "Siliguri": [26.717, 88.429],
    "Jalpaiguri": [26.542, 88.729], "Cooch Behar": [26.324, 89.446],
    "Alipurduar": [26.486, 89.526], "Darjeeling": [27.036, 88.263],
    "Kalimpong": [27.059, 88.469], "Kurseong": [26.886, 88.278],
    "Raiganj": [25.621, 88.124], "Islampur": [26.260, 88.184],
    "Siliguri Corridor": [26.717, 88.429],
    "Chicken's Neck": [26.5, 88.5], "Chickens Neck": [26.5, 88.5],
    "Terai": [26.8, 88.6],
    # Bangladesh
    "Dhaka": [23.810, 90.413], "Chittagong": [22.335, 91.834],
    "Sylhet": [24.899, 91.872], "Cox's Bazar": [21.428, 92.005],
    "Coxs Bazar": [21.428, 92.005], "Bandarban": [22.195, 92.219],
    "Teknaf": [20.861, 92.303], "Khulna": [22.845, 89.540],
    "Rajshahi": [24.374, 88.602], "Rangpur": [25.746, 89.252],
    "Mymensingh": [24.747, 90.407], "Jessore": [23.163, 89.208],
    "Comilla": [23.461, 91.180], "Bogra": [24.848, 89.372],
    "Barisal": [22.701, 90.370], "Narayanganj": [23.623, 90.499],
    "Rangamati": [22.644, 92.201], "Khagrachhari": [23.122, 91.950],
    # Myanmar
    "Naypyidaw": [19.745, 96.129], "Yangon": [16.867, 96.195],
    "Mandalay": [21.978, 96.084], "Tamu": [24.213, 94.301],
    "Sagaing": [21.877, 95.979], "Chin State": [22.500, 93.700],
    "Sagaing Region": [23.500, 95.000], "Rakhine": [20.000, 93.500],
    "Kayah": [19.500, 97.500], "Kachin": [25.500, 96.500],
    # Generic NE
    "Brahmaputra": [27.200, 93.500], "Barak Valley": [24.800, 92.800],
    "Lushai Hills": [23.200, 92.800], "Naga Hills": [25.700, 94.300],
}


# from brief_visuals.py
STATE_CENTERS = {
    "Arunachal Pradesh": [28.0, 94.5], "Assam": [26.2, 92.5],
    "Nagaland": [26.0, 94.5], "Manipur": [24.8, 93.9],
    "Meghalaya": [25.5, 91.3], "Tripura": [23.8, 91.7],
    "Mizoram": [23.2, 92.8], "Sikkim": [27.5, 88.5],
    "West Bengal": [24.5, 88.0], "Bangladesh": [23.7, 90.3],
    "Myanmar": [21.5, 96.5],
}


# from brief_visuals.py
MAP_BOUNDS = {"lon_min": 88.0, "lon_max": 97.5, "lat_min": 21.5, "lat_max": 29.5}


# from routers/trends.py
NER_STATES_FULL = list(dict.fromkeys(NER_STATES + ["Nagaland", "Sikkim"]))


# from routers/brief_monthly.py
BRIEF_STATES_FULL = list(dict.fromkeys(NER_STATES + ["Nagaland", "Sikkim"]))


# from routers/brief_monthly.py
BRIEF_BORDER_COUNTRIES = {"Bangladesh", "Myanmar", "Bhutan", "China", "Nepal"}
