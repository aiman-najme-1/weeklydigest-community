"""Fictional stories from Lantern Vale for the offline WeeklyDigest demo."""

from datetime import UTC, datetime, timedelta

_SOURCES = {
    "science": "Field Notes",
    "technology": "Circuit",
    "economy": "Ledger",
    "sports": "Pace",
}

# Each story has one stable slug and publication time across all three editions.
# The age in hours keeps the examples useful even years after installation.
_STORIES = (
    (
        "night-sky",
        "science",
        1,
        {
            "en": (
                "Mountaintop observatory maps the night sky",
                (
                    "Volunteers on Lantern Peak stitched 84 photographs into a panorama. "
                    "They’re marking the faintest stars visible above the glow of the valley."
                ),
            ),
            "ru": (
                "Горная обсерватория составляет карту ночного неба",
                (
                    "На горе Фонарей волонтёры собрали панораму из 84 снимков. "
                    "Теперь они отмечают самые тусклые звёзды, видимые в зареве огней долины."
                ),
            ),
            "ar": (
                "مرصد على قمة جبل يرسم خريطة السماء ليلاً",
                (
                    "جمع متطوعون على قمة جبل الفوانيس 84 صورة في مشهد بانورامي واحد. "
                    "ويرصدون الآن أخفت النجوم التي يمكن رؤيتها رغم وهج أضواء الوادي."
                ),
            ),
        },
    ),
    (
        "ferry-signs",
        "technology",
        3,
        {
            "en": (
                "Solar signs bring live ferry times to the pier",
                (
                    "Two screens at the Reedwater landing run on sunlight. "
                    "Each time a ferry leaves the far bank, its radio updates the arrival board."
                ),
            ),
            "ru": (
                "На пристани испытывают табло на солнечных батареях",
                (
                    "На Камышовой пристани установили два экрана. Когда паром отходит "
                    "от другого берега, время прибытия на табло обновляется по радиосигналу."
                ),
            ),
            "ar": (
                "شاشات شمسية تعرض مواعيد وصول العبّارات",
                (
                    "يختبر مرفأ القصب شاشتين تعملان بالطاقة الشمسية. وعند انطلاق العبّارة "
                    "من الضفة المقابلة، تحدّث إشارة لاسلكية موعد وصولها على الشاشتين."
                ),
            ),
        },
    ),
    (
        "shared-kiln",
        "economy",
        7,
        {
            "en": (
                "Potters split the cost of firing a single kiln",
                (
                    "Six studios on Clay Lane now fire their pots together on Fridays. "
                    "Each pays for the shelf space its pieces take up."
                ),
            ),
            "ru": (
                "Гончары делят расходы на обжиг в общей печи",
                (
                    "Шесть мастерских Глиняного переулка по пятницам обжигают посуду вместе. "
                    "Плата зависит от того, сколько места на полках печи занимает посуда."
                ),
            ),
            "ar": (
                "خزّافون يتقاسمون كلفة الحرق في فرن واحد",
                (
                    "تجتمع ست ورش من زقاق الطين كل جمعة لحرق أوانيها في فرن مشترك. "
                    "وتدفع كل ورشة بحسب المساحة التي تشغلها قطعها على رفوف الفرن."
                ),
            ),
        },
    ),
    (
        "quiet-half",
        "sports",
        10,
        {
            "en": (
                "Five-a-side league tries a silent first half",
                (
                    "Coaches at Lantern Vale’s first quiet match watched from the stands. "
                    "Players devised hand signals to call for a pass or switch positions."
                ),
            ),
            "ru": (
                "В лиге мини-футбола сыграли первый тайм в тишине",
                (
                    "В Долине Фонарей тренеры наблюдали за игрой с трибун. "
                    "Футболисты придумали жесты, чтобы просить пас или меняться местами."
                ),
            ),
            "ar": (
                "دوري الكرة الخماسية يجرّب شوطاً أول صامتاً",
                (
                    "تابع المدربون المباراة من المدرجات في وادي الفوانيس. "
                    "وابتكر اللاعبون إشارات باليد لطلب الكرة أو تبادل المراكز."
                ),
            ),
        },
    ),
    (
        "frog-chorus",
        "science",
        19,
        {
            "en": (
                "When do the frogs at Reedwater Pond wake up?",
                (
                    "Students set microphones among the reeds for ten nights. "
                    "They’re comparing the first croak of each morning with the water temperature."
                ),
            ),
            "ru": (
                "Когда просыпаются лягушки на Камышовом пруду?",
                (
                    "Школьники десять ночей записывали звуки в камышах. Теперь они сверяют "
                    "время первого утреннего кваканья с температурой воды."
                ),
            ),
            "ar": (
                "متى تستيقظ ضفادع بركة القصب؟",
                (
                    "سجّل الطلاب أصوات البركة بين أعواد القصب لعشر ليالٍ. "
                    "ويقارنون الآن توقيت أول نقيق كل صباح بدرجة حرارة الماء."
                ),
            ),
        },
    ),
    (
        "bike-clips",
        "technology",
        25,
        {
            "en": (
                "Bike workshop prints spare clips on demand",
                (
                    "A repair club on Spoke Street has scanned a dozen clips for old bike lights. "
                    "Riders can print a replacement while they wait."
                ),
            ),
            "ru": (
                "В веломастерской печатают крепления для фонарей",
                (
                    "В клубе на Спицевой улице отсканировали 12 видов креплений для старых "
                    "велофонарей. Новую деталь можно напечатать на 3D-принтере прямо на месте."
                ),
            ),
            "ar": (
                "ورشة دراجات تطبع مشابك المصابيح عند الطلب",
                (
                    "أنشأ نادٍ في شارع العجلات نماذج رقمية لاثني عشر مشبكاً لمصابيح دراجات قديمة. "
                    "وبوسع الزوار طباعة قطعة بديلة في الورشة أثناء انتظارهم."
                ),
            ),
        },
    ),
    (
        "market-shifts",
        "economy",
        33,
        {
            "en": (
                "Market offers two-hour stalls to new vendors",
                (
                    "At Bell Arch Market, a bread stall becomes a flower stand by noon. "
                    "A month-long trial lets first-time sellers rent just a slice of the day."
                ),
            ),
            "ru": (
                "Новичкам на рынке сдают прилавки на два часа",
                (
                    "К полудню на рынке у Звонкой арки место пекаря занимает цветочник. "
                    "Пробная программа краткосрочной аренды для новых продавцов продлится месяц."
                ),
            ),
            "ar": (
                "سوق تؤجّر أكشاكها للبائعين الجدد لساعتين",
                (
                    "عند الظهر يتحول كشك الخبز في سوق قوس الجرس إلى محل للزهور. "
                    "وتتيح تجربة تستمر شهراً للبائعين الجدد استئجار الأكشاك لفترات قصيرة."
                ),
            ),
        },
    ),
    (
        "rowing-rhythm",
        "sports",
        45,
        {
            "en": (
                "Rowers trade stopwatches for a drumbeat",
                (
                    "Three crews on the Ribbon Canal practised keeping time with a drummer "
                    "on the towpath. A riverside camera caught each blade entering the water."
                ),
            ),
            "ru": (
                "Гребцы сменили секундомер на барабан",
                (
                    "Три команды на Ленточном канале гребли в такт барабанщику на берегу. "
                    "Камера снимала, насколько синхронно вёсла погружались в воду."
                ),
            ),
            "ar": (
                "فرق تجديف تضبط إيقاعها على دقات الطبل",
                (
                    "تدرّبت ثلاث فرق في قناة الشريط على إيقاع طبّال يسير على الضفة. "
                    "وسجّلت كاميرا لحظة ملامسة كل مجداف للماء لقياس مدى التزامن."
                ),
            ),
        },
    ),
    (
        "rooftop-shade",
        "science",
        58,
        {
            "en": (
                "Rooftop gardeners put shade to the test",
                (
                    "Half the bean plants on the Bell Arch library roof sit under a woven canopy. "
                    "Gardeners weigh the pots at dusk to track how much water each one loses."
                ),
            ),
            "ru": (
                "На крыше библиотеки изучают, как тень влияет на фасоль",
                (
                    "На крыше библиотеки у Звонкой арки половину горшков с фасолью поставили "
                    "под плетёный навес. Вечером горшки взвешивают, чтобы измерить потерю воды."
                ),
            ),
            "ar": (
                "حديقة على سطح مكتبة تختبر أثر الظل",
                (
                    "وضع البستانيون نصف أصص الفاصوليا على سطح مكتبة قوس الجرس تحت مظلة منسوجة. "
                    "ويزنون الأصص عند الغروب لقياس كمية الماء التي يفقدها كل منها."
                ),
            ),
        },
    ),
    (
        "story-booth",
        "technology",
        77,
        {
            "en": (
                "An old phone booth gets a second life as a jukebox",
                (
                    "Lift the receiver in Lantern Square and dial a number from one to nine. "
                    "Each digit plays a different field recording from the valley’s sound archive."
                ),
            ),
            "ru": (
                "Телефонную будку превратили в звуковой архив",
                (
                    "В будке на Фонарной площади достаточно снять трубку и набрать цифру от "
                    "одного до девяти. У каждой цифры своя запись звуков долины."
                ),
            ),
            "ar": (
                "كشك هاتف قديم يستعيد أصوات الوادي",
                (
                    "يكفي أن ترفع السماعة في ميدان الفوانيس وتختار رقماً من واحد إلى تسعة. "
                    "لكل رقم تسجيل ميداني مختلف من أرشيف أصوات الوادي."
                ),
            ),
        },
    ),
    (
        "cup-deposits",
        "economy",
        99,
        {
            "en": (
                "Cafés pool deposits on reusable cups",
                (
                    "Eight cafés along the Ribbon Canal now accept one another’s cups. "
                    "Every Sunday the owners settle the difference in deposits over breakfast."
                ),
            ),
            "ru": (
                "Восемь кафе ввели общий залог за многоразовые стаканы",
                (
                    "Стакан можно вернуть в любое из восьми кафе на Ленточном канале. "
                    "По воскресеньям владельцы за завтраком сверяют счета по залогам."
                ),
            ),
            "ar": (
                "ثمانية مقاهٍ توحّد نظام استرجاع الأكواب",
                (
                    "يمكن لزبائن مقاهي قناة الشريط استرداد التأمين عند إعادة الكوب إلى أي مقهى "
                    "مشارك. ويسوّي أصحاب المقاهي الحسابات كل أحد على مائدة الإفطار."
                ),
            ),
        },
    ),
    (
        "steady-laps",
        "sports",
        136,
        {
            "en": (
                "Cycle race rewards the steadiest lap times",
                (
                    "Riders at the Lantern Vale velodrome covered three laps with their clocks "
                    "hidden. The smallest gap between fastest and slowest laps won the race."
                ),
            ),
            "ru": (
                "Велогонку выиграл участник с самым ровным темпом",
                (
                    "На велотреке Долины Фонарей гонщики проехали три круга без часов. "
                    "Победил тот, у кого разница между быстрым и медленным кругами была минимальной."
                ),
            ),
            "ar": (
                "سباق دراجات يكافئ ثبات الوتيرة",
                (
                    "قطع المتسابقون ثلاث لفات على مضمار وادي الفوانيس دون النظر إلى الساعة. "
                    "وفاز صاحب أصغر فارق زمني بين أسرع لفة وأبطأ لفة."
                ),
            ),
        },
    ),
)


def sample_articles(now: datetime) -> list[dict]:
    """Return fresh copies in edition order, treating a naive reference time as UTC."""
    if now.utcoffset() is None:
        now = now.replace(tzinfo=UTC)
    now = now.astimezone(UTC)
    articles = []
    for language in ("en", "ru", "ar"):
        for slug, category, hours, editions in _STORIES:
            title, summary = editions[language]
            published_at = now - timedelta(hours=hours)
            articles.append(
                {
                    "title": title,
                    "url": f"https://example.org/{language}/{slug}",
                    "summary": summary,
                    "published_at": published_at.isoformat(timespec="seconds").replace(
                        "+00:00", "Z"
                    ),
                    "source": _SOURCES[category],
                    "category": category,
                    "language": language,
                }
            )
    return articles
