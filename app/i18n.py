"""لغة الواجهة: كوكي lang (en/ar) وقاموس ترجمة."""
import html
import re
from contextvars import ContextVar
lang = ContextVar("lang", default="en")
AR = dict(p.split("=") for p in "Home=الرئيسية|Movies=الأفلام|Showtimes=العروض|Staff=الموظفون|Reception=الاستقبال|Administration=الإدارة|Seat map=خريطة المقاعد|Add movie=إضافة فيلم|Edit=تعديل|Save movie=حفظ الفيلم|English title=العنوان بالإنجليزية|Arabic title=العنوان بالعربية|English description=الوصف بالإنجليزية|Arabic description=الوصف بالعربية|Genre=التصنيف|Duration (minutes)=المدة (دقيقة)|Age rating=التصنيف العمري|Director=المخرج|Cast=طاقم التمثيل|Poster=الملصق|Backdrop=الخلفية العريضة|Saved=تم الحفظ|No movies yet=لا توجد أفلام بعد".split("|"))
def t(text): return _ar(text) if lang.get() == "ar" else _EN.get(text, text)
def _ar(text):
    parts = str(text).split(" / ")   # several genres, e.g. "Drama / Crime"
    if text not in AR and len(parts) > 1 and all(p in AR for p in parts):
        return " / ".join(AR[p] for p in parts)
    return AR.get(text, text)

AR.update(p.split("=",1) for p in """All=الكل|All movies=كل الأفلام|Book Tickets=احجز التذاكر|Catalog=دليل الأفلام|Choose a featured film=اختر فيلماً مميزاً|Choose a showtime=اختر موعد العرض|Details=التفاصيل|Every film in the cinema database. Films with upcoming showtimes come first.=جميع أفلام السينما، وتظهر أولاً الأفلام ذات العروض القادمة.|Everything scheduled for the next 7 days, with live seat availability.=جميع عروض الأيام السبعة القادمة مع المقاعد المتاحة.|Fan concept=تصميم من المعجبين|Featured film=فيلم مميز|Film details=تفاصيل الفيلم|Filter by genre=التصفية حسب النوع|Full schedule=الجدول الكامل|Movie Details=تفاصيل الفيلم|Next film=الفيلم التالي|Previous film=الفيلم السابق|Now Showing=يُعرض الآن|Online booking opens in a later phase. “Preview seats” shows the real seat map of the room, but selecting seats does not create a booking.=الحجز عبر الإنترنت غير متاح بعد. تعرض «معاينة المقاعد» خريطة الصالة الفعلية، ولا يُنشئ اختيار المقاعد حجزاً.|Open menu=فتح القائمة|Close menu=إغلاق القائمة|Preview=معاينة|Preview seats=معاينة المقاعد|Primary=التنقل الرئيسي|Primary mobile=تنقل الجوال|Schedule=المواعيد|Search=بحث|Search by title=ابحث بالعنوان|Seat selection is a preview=اختيار المقاعد للمعاينة فقط|Skip to content=انتقل إلى المحتوى|Staff workspaces=مساحات الموظفين|Upcoming showtimes=العروض القادمة|Today's showtimes=عروض اليوم|Today's Showtimes=عروض اليوم|Workspaces=مساحات العمل|Workspaces · layout preview=مساحات العمل · معاينة|Back to cinema site=العودة إلى موقع السينما|Administration tools=أدوات الإدارة|Confirmed bookings=الحجوزات المؤكدة|Food & drinks=المأكولات والمشروبات|Key figures=المؤشرات الرئيسية|Planned=مخطط|Reports=التقارير|Rooms=الصالات|Revenue (confirmed)=الإيرادات المؤكدة|Seats reserved (upcoming)=المقاعد المحجوزة القادمة|CineBook Studio — cinema booking=CineBook Studio — حجز السينما|CineBook Studio — home=CineBook Studio — الرئيسية|CineBook Studio — now showing=CineBook Studio — يُعرض الآن|Movie artwork is shown for university demonstration only; usage rights must be confirmed before any public distribution. Items marked “Fan concept” are unofficial artwork, not verified releases.=صور الأفلام للعرض الجامعي فقط، ويجب التأكد من حقوق الاستخدام قبل أي نشر. العناصر الموسومة «تصميم من المعجبين» غير رسمية.|· university software engineering project=· مشروع جامعي في هندسة البرمجيات|Action=أكشن|Sci-Fi=خيال علمي|Mystery=غموض|Standard=عادية|Feature on Homepage=عرض في الصفحة الرئيسية|Featured order=ترتيب العرض|Drag to position=اسحب لضبط الموضع|Desktop=الحاسوب|Mobile and tablet=الجوال والجهاز اللوحي|Reset position=إعادة ضبط الموضع""".split("|"))
WORDS = dict(p.split("=") for p in "Today=اليوم|Tomorrow=غداً|Next=التالي|seats left=مقعداً متبقياً|Monday=الاثنين|Tuesday=الثلاثاء|Wednesday=الأربعاء|Thursday=الخميس|Friday=الجمعة|Saturday=السبت|Sunday=الأحد|Mon=الاثنين|Tue=الثلاثاء|Wed=الأربعاء|Thu=الخميس|Fri=الجمعة|Sat=السبت|Sun=الأحد|December=ديسمبر|January=يناير|Dec=ديسمبر|Jan=يناير|February=فبراير|March=مارس|April=أبريل|May=مايو|June=يونيو|July=يوليو|August=أغسطس|September=سبتمبر|October=أكتوبر|November=نوفمبر|Feb=فبراير|Mar=مارس|Apr=أبريل|Jun=يونيو|Jul=يوليو|Aug=أغسطس|Sep=سبتمبر|Oct=أكتوبر|Nov=نوفمبر|VIP=كبار الشخصيات|IMAX=آيماكس|Action=أكشن|Sci-Fi=خيال علمي|Mystery=غموض|Standard=عادية".split("|"))
_WORD = re.compile(r"(?<![\w-])(" + "|".join(sorted(map(re.escape, WORDS), key=len, reverse=True)) + r")(?![\w-])")
_NODE = re.compile(r'(<(?:script|style)\b.*?</(?:script|style)>|<(?:bdi|b|strong|small)\b[^<>]*translate="no"[^<>]*>[^<]*</(?:bdi|b|strong|small)>)|>([^<>]+)<|\b(aria-label|placeholder|title)="([^"]*)"', re.S)


def _phrase(raw):
    raw = re.sub(r"\b(\d+)h (\d+)m\b", r"\1 س \2 د", raw)
    key = " ".join(html.unescape(raw).split())
    if key in AR:
        return raw.replace(raw.strip(), html.escape(AR[key]))
    swapped = _WORD.sub(lambda m: WORDS[m[1]], raw)
    # تُقبل ترجمة الكلمات فقط إذا لم يبق نص إنجليزي (حتى لا تتشوه الأوصاف والعناوين)
    return raw if re.search("[A-Za-z]{2}", html.unescape(swapped)) else swapped


AR.update(p.split("=") for p in "Adventure=مغامرة|Animation=رسوم متحركة|Comedy=كوميديا|Drama=دراما|Fantasy=فانتازيا|Horror=رعب|Romance=رومانسي|Thriller=إثارة|Documentary=وثائقي|Unspecified=غير محدد|Overview=نظرة عامة|Back to cinema site=العودة إلى السينما|Movie information=معلومات الفيلم|Artwork=الصور|Homepage settings=إعدادات الصفحة الرئيسية|Custom genre=تصنيف آخر|Zoom=التكبير|Tablet (shares mobile)=اللوحي (يشارك الجوال)|Mobile=الجوال|Featured films appear in the homepage Hero (first 6 by order).=تظهر الأفلام المميزة في مقدمة الصفحة الرئيسية (أول 6 حسب الترتيب).|Check the room values.=تحقق من بيانات الصالة.|Edit room=تعديل صالة|Save=حفظ|A room with showtimes cannot change its seat layout.=لا يمكن تغيير مقاعد صالة لها عروض.|Room name already exists.=اسم الصالة مستخدم.".split("|"))

def phrase(text):
    """ترجمة قيمة واحدة (تُستخدم لبيانات JavaScript)."""
    return _phrase(text) if lang.get() == "ar" else text


def localize(page):
    """ترجمة نصوص الصفحة الثابتة من القاموس المركزي."""
    def node(m):
        if m[1]:
            return m[1]
        if m[2] is not None:
            return ">" + _phrase(m[2]) + "<"
        return f'{m[3]}="{_phrase(m[4])}"'
    return _NODE.sub(node, page)

AR.update({"Administration — CineBook Studio": "الإدارة — CineBook Studio", "Movies — CineBook Studio": "الأفلام — CineBook Studio",
           "Showtimes — CineBook Studio": "العروض — CineBook Studio", "This workspace is a": "مساحة العمل هذه",
           "layout foundation": "تخطيط أولي", "); management screens are planned for Phase 4+.": ")؛ بعض شاشات الإدارة لم تُنفّذ بعد.",
           ". The figures below are live (from": ". الأرقام أدناه فعلية (من", "Workspace layout preview": "معاينة تخطيط مساحة العمل"})

AR.update(p.split("=", 1) for p in "Showtimes coming soon=مواعيد العرض قريباً|Add showtime=إضافة عرض|Add room=إضافة صالة|Movie=الفيلم|Room=الصالة|Room name=اسم الصالة|Date and time=التاريخ والوقت|Ticket price=سعر التذكرة|Rows=عدد الصفوف|Seats per row=المقاعد في كل صف|Room type=نوع الصالة|Cancel showtime=إلغاء العرض|scheduled=مجدول|cancelled=ملغى|Save movie and add showtime=حفظ الفيلم وإضافة عرض|This showtime has bookings and cannot be cancelled here.=لهذا العرض حجوزات ولا يمكن إلغاؤه من هنا.|Enter a valid date, time and price.=أدخل تاريخاً ووقتاً وسعراً صحيحاً.".split("|"))

AR.update(p.split("=", 1) for p in "Staff Login=دخول الموظفين|Username=اسم المستخدم|Password=كلمة المرور|Show password=إظهار كلمة المرور|Log in=تسجيل الدخول|Design preview: sign-in is not active yet. Nothing is sent or checked.=معاينة تصميم: تسجيل الدخول غير مفعّل بعد، ولا تُرسل البيانات أو تُفحص.|Enter your username and password.=أدخل اسم المستخدم وكلمة المرور.|Sign-in is not available yet.=تسجيل الدخول غير متاح بعد.|Collapse or expand sidebar=طي أو توسيع القائمة الجانبية|Edit showtime=تعديل العرض|Cancel=إلغاء|Director=المخرج|Cast=طاقم التمثيل|Today's showtimes=عروض اليوم|Total movies=عدد الأفلام|A showtime with bookings or a cancelled one cannot be edited.=لا يمكن تعديل عرض ملغى أو له حجوزات.|The room is not free at that time.=الصالة غير متاحة في هذا الوقت.".split("|"))
AR["Staff sign-in is a layout foundation only and is not active yet."] = "دخول الموظفين تصميم أولي فقط وغير مفعّل بعد."

# Booking, ticket and reception strings
_BOOKING_AR = """My booking=حجزي
Your selection=اختيارك
Ticket summary=ملخص التذاكر
Screen=الشاشة
Row=الصف
Seat=المقعد
available=متاح
selected=مختار
reserved=محجوز
Available=متاح
Selected=مختار
Reserved=محجوز
You can select up to {n} seats.=يمكنك اختيار {n} مقاعد كحد أقصى.
No seats selected yet. Choose up to {n}.=لم تختر أي مقعد بعد. اختر حتى {n} مقاعد.
Seats=المقاعد
Total=المجموع
Your name=اسمك
Enter your name.=أدخل اسمك.
Confirm booking=تأكيد الحجز
JavaScript is needed to select seats.=يلزم تفعيل JavaScript لاختيار المقاعد.
No online payment. Pay at the cinema desk.=لا يوجد دفع إلكتروني. ادفع في شباك السينما.
These seats were just taken. Please choose other seats:=حُجزت هذه المقاعد للتو. اختر مقاعد أخرى:
booking_error_name_required=أدخل اسمك.
booking_error_name_long=الاسم طويل جداً.
booking_error_no_seats=اختر مقعداً واحداً على الأقل.
booking_error_too_many=عدد المقاعد يتجاوز الحد المسموح.
booking_error_show_cancelled=أُلغي هذا العرض ولا يمكن حجزه.
booking_error_show_past=بدأ هذا العرض ولا يمكن حجزه.
booking_error_already_cancelled=هذا الحجز ملغى مسبقاً.
booking_error_used=لا يمكن إلغاء حجز تم تسجيل دخوله.
booking_error_too_late=انتهت مهلة الإلغاء (ساعتان قبل العرض).
booking_error_changed=تغيّرت حالة الحجز. أعد تحميل الصفحة.
booking_error_=تعذر إتمام الحجز. حاول مرة أخرى.
{free} of {total} seats free={free} مقعداً متاحاً من {total}
Almost full · {n} left=أوشكت على الامتلاء · بقي {n}
Sold out=نفدت التذاكر
This showtime can no longer be booked=لم يعد حجز هذا العرض ممكناً
Choose another showtime.=اختر موعداً آخر.
Your ticket=تذكرتك
Booking confirmed. Show this QR code at reception.=تم تأكيد الحجز. أظهر رمز QR في الاستقبال.
Confirmed=مؤكد
Checked in=تم الدخول
Cancelled=ملغى
Customer name=اسم الزبون
Date=التاريخ
Time=الوقت
Tickets=عدد التذاكر
Total price=السعر الإجمالي
QR code with the booking reference=رمز QR يحتوي رقم الحجز
Booking reference=رقم الحجز
This ticket is cancelled and not valid for entry.=هذه التذكرة ملغاة ولا تصلح للدخول.
Print ticket=طباعة التذكرة
Return to cinema=العودة إلى السينما
Save your reference. You can reopen this ticket under “My booking” with the reference and your name.=احتفظ برقم الحجز. يمكنك فتح التذكرة من «حجزي» باستخدام الرقم واسمك.
Cancel this booking=إلغاء هذا الحجز
Your seats will be released. Cancellation is possible until=ستصبح مقاعدك متاحة لغيرك. يمكن الإلغاء حتى
Yes, cancel booking=نعم، ألغِ الحجز
Enter your booking reference and the name used when booking.=أدخل رقم الحجز والاسم المستخدم عند الحجز.
No booking matches this reference and name.=لا يوجد حجز يطابق هذا الرقم والاسم.
Name on the booking=الاسم المسجل في الحجز
Find booking=البحث عن الحجز
Check a ticket=فحص تذكرة
Camera unavailable. Scan from a photo or type the reference.=الكاميرا غير متاحة. امسح من صورة أو اكتب رقم الحجز.
No QR code found in that image.=لم يُعثر على رمز QR في الصورة.
Scan with camera=المسح بالكاميرا
Scan from a photo=المسح من صورة
Stop camera=إيقاف الكاميرا
Point the camera at the ticket QR code. A USB scanner can type straight into the reference box.=وجّه الكاميرا إلى رمز QR على التذكرة. ويمكن لقارئ USB الكتابة مباشرة في خانة رقم الحجز.
No booking exists with this reference.=لا يوجد حجز بهذا الرقم.
Valid ticket. Verify the details, then check in.=تذكرة صالحة. تحقق من التفاصيل ثم سجّل الدخول.
Already checked in.=سبق تسجيل دخول هذه التذكرة.
This booking is cancelled. Do not admit.=هذا الحجز ملغى. لا تسمح بالدخول.
This showtime is cancelled.=هذا العرض ملغى.
This ticket is for a later date. Check-in opens on the day of the show.=هذه التذكرة لتاريخ لاحق. يُفتح تسجيل الدخول يوم العرض.
This show has ended.=انتهى هذا العرض.
Check-in successful. Enjoy the film.=تم تسجيل الدخول بنجاح. مشاهدة ممتعة.
Booking status=حالة الحجز
Admission=الدخول
Not checked in=لم يسجل الدخول
Check in=تسجيل الدخول للعرض
Open ticket=فتح التذكرة
No showtimes today=لا توجد عروض اليوم
Add a showtime in Administration.=أضف عرضاً من صفحة الإدارة.
Bookings=الحجوزات
No bookings yet=لا توجد حجوزات بعد
Bookings for this showtime will appear here.=ستظهر حجوزات هذا العرض هنا.
Reception tools=أدوات الاستقبال
Booking lookup=البحث عن حجز
Snack orders=طلبات المأكولات
VIP=كبار الشخصيات
Swipe sideways to see all seats.=مرّر أفقياً لرؤية كل المقاعد.
IMAX=آيماكس
Seat {n}=المقعد {n}
seats free=مقعداً متاحاً
Sold Out=نفدت التذاكر
No upcoming shows=لا عروض قادمة
No upcoming showtimes=لا توجد عروض قادمة
This film has no scheduled showtimes yet.=لا توجد عروض مجدولة لهذا الفيلم بعد.
Browse other films=تصفح أفلاماً أخرى
Choose seats=اختر المقاعد"""
AR.update(line.split("=", 1) for line in _BOOKING_AR.splitlines())
_EN = {
    "booking_error_snack_unavailable": "A selected snack is no longer available. Check your choice, then confirm.",
    "booking_error_snack_quantity": "Invalid quantity.",
    "booking_error_name_required": "Enter your name.",
    "booking_error_name_long": "The name is too long.",
    "booking_error_no_seats": "Select at least one seat.",
    "booking_error_too_many": "That is more seats than one booking allows.",
    "booking_error_show_cancelled": "This showtime was cancelled and cannot be booked.",
    "booking_error_show_past": "This showtime has started and cannot be booked.",
    "booking_error_already_cancelled": "This booking is already cancelled.",
    "booking_error_used": "A checked-in booking, or one with collected snacks, cannot be cancelled.",
    "booking_error_too_late": "The cancellation deadline (2 hours before the show) has passed.",
    "booking_error_changed": "This booking has just changed. Reload the page.",
    "booking_error_": "The booking could not be completed. Please try again.",
}

# v57 strings
_V57_AR = """Choose a date=اختر التاريخ
Choose a time=اختر الوقت
Continue=متابعة
Download Ticket=تنزيل التذكرة
Download cancelled record=تنزيل سجل الإلغاء
Print=طباعة
No poster=لا توجد صورة
Show this QR code at reception.=أظهر رمز QR في الاستقبال.
Enable JavaScript to download the ticket, or take a screenshot.=فعّل JavaScript لتنزيل التذكرة، أو التقط صورة للشاشة.
The image could not be created. Please take a screenshot instead.=تعذر إنشاء الصورة. التقط صورة للشاشة.
Ticket image ready. Check your Downloads; if nothing was saved, press and hold the image below.=صورة التذكرة جاهزة. تحقق من التنزيلات، وإن لم تُحفظ فاضغط مطولاً على الصورة أدناه.
Ready for check-in=جاهزة للدخول
Showtime cancelled=العرض ملغى
Wrong show day=ليس يوم العرض
Show ended=انتهى العرض
Key figures=الأرقام الرئيسية
Revenue (confirmed)=الإيرادات (المؤكدة)
Movies=الأفلام
Confirmed bookings=الحجوزات المؤكدة
Seats reserved (upcoming)=المقاعد المحجوزة (القادمة)
Upcoming showtimes=العروض القادمة
Scheduled showtimes will appear here.=ستظهر العروض المجدولة هنا.
Food & drinks=المأكولات والمشروبات
Reports=التقارير
Edit movie=تعديل الفيلم
Back to movies=العودة إلى الأفلام
Image positioning and zoom=موضع الصورة والتكبير
Edit room=تعديل الصالة
Period=الفترة
Upcoming=القادمة
Past=السابقة
All=الكل
All rooms=كل الصالات
All movies=كل الأفلام
Apply filters=تطبيق التصفية
Clear=مسح
Scheduled=مجدول
Ended=انتهى
Locked: has bookings=مقفل: توجد حجوزات
Cancel this showtime?=هل تريد إلغاء هذا العرض؟
No showtimes match=لا توجد عروض مطابقة
Change the filters or add a showtime.=غيّر التصفية أو أضف عرضاً.
Showing the first 200. Narrow the filters to see more.=تظهر أول 200 نتيجة. ضيّق التصفية لرؤية غيرها.
A showtime with bookings or a cancelled one cannot be edited.=لا يمكن تعديل عرض ملغى أو عليه حجوزات.
The room is not free at that time.=الصالة غير متاحة في هذا الوقت.
This showtime has bookings and cannot be cancelled here.=على هذا العرض حجوزات ولا يمكن إلغاؤه من هنا.
Room name already exists.=اسم الصالة مستخدم.
A room with showtimes cannot change its seat layout.=لا يمكن تغيير مقاعد صالة لها عروض.
Enter a valid date, time and price.=أدخل تاريخاً ووقتاً وسعراً صحيحاً.
Check the room values.=تحقق من بيانات الصالة.
Standard=عادية
Seats per row=مقاعد كل صف
Rows=الصفوف"""
for _key, _value in (line.split("=", 1) for line in _V57_AR.splitlines()):
    AR.setdefault(_key, _value)

# v58 strings
_V58_AR = """Snacks & drinks=المأكولات والمشروبات
Optional=اختياري
Remove one=إنقاص واحد من
Add one=إضافة واحد من
Quantity=الكمية
Ticket subtotal=مجموع التذاكر
Snack subtotal=مجموع المأكولات
booking_error_snack_unavailable=لم يعد أحد الأصناف المختارة متوفراً. راجع اختيارك ثم أكّد.
booking_error_snack_quantity=كمية غير صالحة.
Mark snacks collected=تأكيد استلام المأكولات
Collected=تم الاستلام
Pending=بانتظار الاستلام
View details=عرض التفاصيل
Seats booked=المقاعد المحجوزة
Workspaces=أقسام العمل
Homepage=الصفحة الرئيسية
Snacks=المأكولات
Homepage films=أفلام الصفحة الرئيسية
View homepage=عرض الصفحة الرئيسية
These films rotate in the homepage hero, in this order.=تظهر هذه الأفلام بالتناوب أعلى الصفحة الرئيسية وبهذا الترتيب.
Automatic list. Your first change saves it as your own list, so nothing on screen is replaced.=قائمة تلقائية. عند أول تغيير تُحفظ كقائمتك، ولا يُستبدل أي فيلم معروض.
Add a film=إضافة فيلم
Add to homepage=إضافة إلى الرئيسية
Move up=تحريك للأعلى
Move down=تحريك للأسفل
Remove from homepage=إزالة من الرئيسية
No films to show yet.=لا توجد أفلام لعرضها بعد.
Removing a film here does not delete it. If you remove every film, the homepage returns to the automatic list.=الإزالة من هنا لا تحذف الفيلم. وإذا أزلت جميع الأفلام تعود الصفحة الرئيسية إلى القائمة التلقائية.
Remove film=إزالة فيلم
This film is archived.=هذا الفيلم مؤرشف.
Restore film=استعادة الفيلم
This film has showtimes, so it cannot be permanently deleted. Archiving hides it from customers and the homepage, and stops new bookings. Existing tickets stay valid and nothing is deleted.=لهذا الفيلم عروض مسجلة، لذلك لا يمكن حذفه نهائياً. الأرشفة تخفيه عن الزبائن وعن الصفحة الرئيسية وتوقف الحجوزات الجديدة. تبقى التذاكر الحالية صالحة ولا يُحذف شيء.
Archive film=أرشفة الفيلم
Nothing refers to this film. Deleting it is permanent; its image files stay on disk.=لا توجد سجلات مرتبطة بهذا الفيلم. الحذف نهائي، وتبقى ملفات صوره على الجهاز.
Delete permanently=حذف نهائي
Archive instead=أرشفة بدلاً من الحذف
Active=النشطة
Archived=المؤرشفة
Featured=مميز
Restore=استعادة
Remove=إزالة
Last=في الآخر
Film deleted.=حُذف الفيلم.
Film archived.=أُرشف الفيلم.
Film restored.=استُعيد الفيلم.
This film has showtimes or bookings, so it can only be archived.=لهذا الفيلم عروض أو حجوزات، لذلك يمكن أرشفته فقط.
Restore this film before adding showtimes.=استعد الفيلم قبل إضافة عروض له.
Snack menu=قائمة المأكولات
English name=الاسم بالإنجليزية
Arabic name=الاسم بالعربية
Price=السعر
Icon=الأيقونة
Food=طعام
Drink=شراب
Available to customers=متاح للزبائن
Add item=إضافة صنف
Unavailable=غير متاح
Enter an English and an Arabic name (60 characters at most).=أدخل اسماً بالإنجليزية وآخر بالعربية (60 حرفاً كحد أقصى).
Enter a price between 0.01 and 1000.00.=أدخل سعراً بين 0.01 و1000.00.
booking_error_used=لا يمكن إلغاء حجز تم تسجيل دخوله أو استلام مأكولاته."""
AR.update(line.split("=", 1) for line in _V58_AR.splitlines())

AR.update({
    "This page doesn't exist": "هذه الصفحة غير موجودة",
    "The page you were looking for was moved or never existed.": "الصفحة التي تبحث عنها نُقلت أو لم تكن موجودة.",
    "Back to home": "العودة إلى الرئيسية", "Page not found — CineBook Studio": "الصفحة غير موجودة — CineBook Studio",
    "Staff Login — CineBook Studio": "دخول الموظفين — CineBook Studio",
    "No movies match": "لا توجد أفلام مطابقة", "Show all movies": "عرض كل الأفلام",
    "Try a different title or clear the genre filter": "جرّب عنواناً آخر أو أزل تصفية النوع",
    "Try a different title or clear the genre filter.": "جرّب عنواناً آخر أو أزل تصفية النوع.",
    "Legend": "دليل الألوان", "CineBook Studio — customer site": "CineBook Studio — موقع الزبائن",
    "CineBook Studio — home": "CineBook Studio — الرئيسية", "preview": "معاينة", "Close menu": "إغلاق القائمة",
    "Movie title is required.": "عنوان الفيلم مطلوب.", "Enter an English title (200 characters at most).": "أدخل عنواناً بالإنجليزية (200 حرف كحد أقصى).",
    "Duration must be between 1 and 600 minutes.": "يجب أن تكون المدة بين 1 و600 دقيقة.",
    "Image must be 8 MB or smaller.": "يجب ألا يتجاوز حجم الصورة 8 ميغابايت.",
    "Upload a valid JPG, PNG or WebP image.": "ارفع صورة صالحة بصيغة JPG أو PNG أو WebP.",
})
import re as _re
# aria-labels that carry a film title
_PREFIXES = {"Poster not available for ": "لا يتوفر ملصق لفيلم "}
_plain_phrase = _phrase


def _phrase(raw):
    for english, arabic in _PREFIXES.items():
        if raw.startswith(english):
            return arabic + raw[len(english):]
    match = _re.fullmatch(r"Movie '(.*)' already exists\.", html.unescape(raw.strip()))
    if match:
        return html.escape(f"الفيلم «{match[1]}» موجود مسبقاً.")
    key = " ".join(html.unescape(raw).split())
    if " / " in key and all(p in AR for p in key.split(" / ")):
        return raw.replace(raw.strip(), html.escape(_ar(key)))
    return _plain_phrase(raw)

# Staff sign-in
AR.update({
    "Administration Login": "دخول الإدارة", "Reception Login": "دخول الاستقبال", "Log out": "تسجيل الخروج",
    "Incorrect username or password.": "اسم المستخدم أو كلمة المرور غير صحيحة.",
    "Staff sign-in is not configured. See the README.": "تسجيل دخول الموظفين غير مُعدّ. راجع ملف README.",
})

# Film genres and facts
AR.update({
    "Crime": "جريمة", "Family": "عائلي", "Musical": "موسيقي", "Historical": "تاريخي",
    "Release year": "سنة الإصدار",
})

# Reception desk
AR.update({'Bookings today': 'حجوزات اليوم', 'Seats booked today': 'المقاعد المحجوزة اليوم', 'Checked in today': 'دخلوا اليوم', 'Upcoming showtimes': 'العروض القادمة', 'Starting soon': 'يبدأ قريباً', 'Book for customer': 'حجز لزبون', "Today's bookings": 'حجوزات اليوم', 'Booking reference or customer name': 'رقم الحجز أو اسم الزبون', 'Waiting for entry': 'بانتظار الدخول', "Today's bookings will appear here.": 'ستظهر حجوزات اليوم هنا.'})

AR.update({"All time": "منذ البداية", "In the catalog now": "في الدليل حالياً", "Today, excluding cancelled": "اليوم، دون الملغاة", "Showtimes not yet started": "عروض لم تبدأ بعد", "Upcoming occupancy": "إشغال العروض القادمة", "Reserved seats by show date": "المقاعد المحجوزة حسب تاريخ العرض"})
