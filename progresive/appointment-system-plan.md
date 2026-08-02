# طرح اجرایی سامانه نوبت‌دهی هلسا ـ نسخه ۲

> وضعیت سند: آماده اجرا پس از تأیید تصمیم‌های کسب‌وکاری بخش ۲۹
> دامنه این سند: طراحی و برنامه اجرای نوبت‌دهی؛ این فایل به‌تنهایی هیچ تغییری در کد ایجاد نمی‌کند.

## ۱. خلاصه تصمیم معماری

سامانه نوبت‌دهی در یک اپ مستقل Django به نام `appointments` پیاده‌سازی شود و از مدل `Patient`، زیرساخت کاوه‌نگار، ابزارهای تاریخ شمسی، گزارش PDF و رهگیری بازدید فعلی پروژه استفاده کند، اما منطق رزرو، ظرفیت، گردش وضعیت و صف پیامک خود را مستقل و قابل تست نگه دارد.

تصمیم‌های اصلی:

* بازه‌های قابل رزرو از قبل و برای یک افق محدود تولید و در `AppointmentSlot` ذخیره شوند؛ هنگام مشاهده تقویم، بازه جدید ساخته نشود.
* مرجع نهایی ظرفیت، شمارش نوبت‌های ظرفیت‌گیر در تراکنش و زیر قفل همان بازه است؛ JavaScript و عدد نمایش‌داده‌شده به بیمار مرجع قطعی نیستند.
* محیط عملیاتی رزرو هم‌زمان باید MySQL با جدول‌های InnoDB باشد. SQLite فقط برای توسعه و تست‌های غیرهم‌زمان پذیرفته است، چون `select_for_update()` در SQLite تضمین قفل سطری مورد نیاز را نمی‌دهد.
* `pending` و `confirmed` ظرفیت را اشغال می‌کنند. صف انتظار، پرداخت آنلاین و نوبت تکرارشونده در نسخه اول خارج از دامنه‌اند.
* ثبت نوبت، بیمار جدید را به‌طور خودکار در `Patient` ایجاد نمی‌کند؛ فقط بیمار موجودی که موبایل و کد ملی هر دو دقیقاً به او تعلق دارند متصل می‌شود. این تصمیم از فعال‌شدن ناخواسته سیگنال فعلی پیامک ثبت‌نام جلوگیری می‌کند.
* ارسال پیامک از الگوی outbox پایدار استفاده کند. thread فعلی پروژه می‌تواند فقط ارسال را سریع‌تر آغاز کند، اما نباید تنها تضمین تحویل باشد.
* کد پیگیری به‌صورت متن خام در دیتابیس نگهداری نشود. مقدار قابل ارائه به بیمار یک‌بار تولید و نسخه HMAC آن برای جست‌وجوی دقیق ذخیره شود.
* تمام تغییر وضعیت‌ها و جابه‌جایی‌ها فقط از service layer انجام و در لاگ ممیزی ثبت شوند؛ ادمین یا view مستقیماً فیلد `status` را تغییر ندهد.
* رابط عمومی فارسی، RTL، mobile-first و قابل استفاده بدون JavaScript باشد؛ JavaScript فقط تجربه انتخاب روز و ساعت را بهتر کند.

## ۲. هدف، دامنه و موارد خارج از دامنه

### هدف نسخه اول

* بیمار پزشک، روز و ساعت واقعاً قابل رزرو را ببیند و درخواست نوبت ثبت کند.
* ثبت درخواست در حالت پیش‌فرض `pending` باشد و با تنظیم سراسری یا تنظیم پزشک بتوان آن را خودکار تأیید کرد.
* مدیر پزشک، برنامه هفتگی، استثنا، بازه، نوبت، جابه‌جایی، پیامک و گزارش را از Django Admin مدیریت کند.
* بیمار با موبایل و کد پیگیری وضعیت را ببیند و تا مهلت مجاز نوبت خود را لغو کند.
* پیامک درخواست، تأیید، جابه‌جایی، لغو و یادآوری قابل پیکربندی، قابل retry و قابل ممیزی باشد.
* شکست پیامک هرگز ثبت، تأیید، لغو یا جابه‌جایی نوبت را rollback نکند.
* ویزیت آنلاین به‌شکل صادقانه، قابل تنظیم و بدون ادعای قیمت غیرواقعی پیشنهاد شود.

### خارج از دامنه نسخه اول

* پرداخت، کیف پول، بیمه، نسخه‌نویسی و پرونده پزشکی.
* صف انتظار و ارتقای خودکار آن به نوبت قطعی.
* ورود بیمار با رمز، OTP یا حساب کاربری کامل.
* رزرو آفلاین. اگر سایت بعداً PWA شود، فقط پوسته و فایل‌های ایستا cache شوند؛ availability، وضعیت و عملیات نوبت هرگز از cache آفلاین پاسخ داده نشوند.
* برنامه‌ای که از نیمه‌شب عبور می‌کند؛ چنین حضوری باید در دو بازه مربوط به دو روز ثبت شود.
* وابستگی اجباری به Celery یا Redis در نسخه اول.

## ۳. انطباق با پروژه فعلی

در زمان اجرای این طرح باید این واقعیت‌های پروژه حفظ شوند:

* نسخه فعلی `Django==5.2.15` است و پایگاه داده پیش‌فرض توسعه SQLite و محیط واقعی قابل تنظیم روی MySQL است.
* `Patient.mobile` و `Patient.national_code` یکتا هستند و ایجاد `Patient`، سیگنال پیامک ثبت‌نام را فعال می‌کند.
* ارسال فعلی پیامک در `patients/sms_tasks.py` با daemon thread انجام می‌شود و در خاموشی یا restart پردازش تضمین تحویل ندارد.
* تنظیمات پیامک فقط باید از `KAVENEGAR_API_KEY` و نام templateهای مجاز خوانده شوند؛ هیچ کلید یا داده واقعی وارد مخزن نشود.
* تبدیل و نمایش شمسی از ابزار موجود `patients/datetime.py` استفاده کند. قبل از افزودن کتابخانه جدید، همان ابزار با تست سال کبیسه و اسفند تکمیل شود.
* مسیر فعلی `/order/` به ویزیت آنلاین در Medogram هدایت می‌شود. برای حفظ سازگاری، CTAهای جدید ترجیحاً به یک redirect داخلی کنترل‌شده هدایت شوند و مقصد از تنظیمات/پزشک خوانده شود.
* رهگیری عمومی با `PublicVisitTrackingMiddleware` و `VisitEvent` انجام می‌شود و metadata نباید شامل نام، موبایل، کد ملی، کد پیگیری، یادداشت یا محتوای فرم باشد.
* PDF و تاریخ فارسی در ادمین موجود است؛ helperهای مشترک استخراج و reuse شوند، نه اینکه منطق مشابه دوباره نوشته شود.

## ۴. ساختار پیشنهادی اپ

```text
appointments/
├── admin.py
├── apps.py
├── choices.py
├── forms.py
├── models.py
├── permissions.py
├── selectors.py
├── services/
│   ├── availability.py
│   ├── booking.py
│   ├── scheduling.py
│   ├── transitions.py
│   └── sms_outbox.py
├── sms.py
├── urls.py
├── views.py
├── management/commands/
│   ├── generate_appointment_slots.py
│   ├── queue_appointment_reminders.py
│   ├── process_appointment_sms.py
│   └── purge_appointment_security_events.py
├── templates/appointments/
├── static/appointments/
└── tests/
    ├── factories.py
    ├── test_admin.py
    ├── test_availability.py
    ├── test_booking.py
    ├── test_concurrency.py
    ├── test_forms.py
    ├── test_models.py
    ├── test_public_views.py
    ├── test_scheduling.py
    ├── test_sms.py
    └── test_transitions.py
```

`selectors.py` فقط queryهای خواندنی و بهینه را نگه دارد. هر عملیات تغییردهنده در `services/` باشد. import یک service از view/admin مجاز است، اما service نباید به view یا admin وابسته شود.

مسیر اپ در `config/urls.py` زیر `/appointments/` اضافه و فعال‌سازی عمومی با feature flag انجام شود تا مدل‌ها و برنامه‌ها پیش از انتشار رابط آماده شوند.

## ۵. قواعد تغییرناپذیر دامنه

این قواعد باید هم در service و تا جای ممکن با constraint پایگاه داده enforce شوند:

1. هر بازه نیمه‌باز است: `[start_at, end_at)`؛ دو بازه‌ای که یکی دقیقاً با پایان دیگری شروع می‌شود هم‌پوشان نیستند.
2. `end_at` باید بعد از `start_at` و ظرفیت حداقل یک باشد.
3. فقط Slot با وضعیت `open`، در آینده، داخل افق رزرو و خارج از حداقل زمان آماده‌سازی رزرو می‌شود.
4. وضعیت‌های `pending` و `confirmed` ظرفیت را اشغال می‌کنند؛ سایر وضعیت‌ها ظرفیت را آزاد می‌کنند.
5. تعداد نوبت‌های ظرفیت‌گیر یک Slot هیچ‌گاه نباید از `capacity` بیشتر شود.
6. هر بیمار برای یک Slot فقط یک نوبت ظرفیت‌گیر دارد و نمی‌تواند دو نوبت فعال هم‌پوشان نزد پزشکان مختلف داشته باشد.
7. تغییر وضعیت فقط مطابق جدول بخش ۱۰ مجاز است.
8. Slot دارای نوبت حذف یا زمانش بازنویسی نمی‌شود؛ فقط مسدود/بازنشسته می‌شود یا برای تغییر، Slot جدید ساخته می‌شود.
9. هیچ تماس شبکه‌ای، تولید PDF یا ارسال پیامک داخل تراکنش رزرو انجام نشود.
10. همه زمان‌ها timezone-aware و ذخیره استاندارد Django باشند؛ تصمیم‌های روز/ساعت با timezone تهران گرفته شوند.
11. تغییر برنامه قدیمی نباید تاریخچه نوبت‌های ثبت‌شده را تغییر دهد.
12. endpoint عمومی هرگز تعداد/هویت سایر بیماران یا یادداشت مدیریتی را افشا نکند.

## ۶. مدل `Doctor`

فیلدهای پیشنهادی:

* `public_id`: UUID یکتا برای استفاده در API و URL عمومی؛ شناسه ترتیبی دیتابیس افشا نشود.
* `full_name`, `specialty`, `medical_council_code`, `description`.
* `visit_duration_minutes`: پیش‌فرض مدت نوبت.
* `default_capacity`: پیش‌فرض ظرفیت هر Slot.
* `is_active`, `display_order`.
* `auto_confirm_override`: سه‌حالته؛ ارث‌بری از تنظیم سراسری، فعال یا غیرفعال.
* `online_visit_enabled`, `online_visit_url`.
* `online_visit_price_rials`, `in_person_visit_price_rials`: `PositiveBigIntegerField` اختیاری و صریحاً برحسب ریال.
* `created_at`, `updated_at`.

قواعد:

* مدت در نسخه اول در محدوده معقول، برای مثال ۵ تا ۲۴۰ دقیقه، اعتبارسنجی شود.
* حذف پزشک پس از ایجاد برنامه/Slot/نوبت ممنوع و `is_active=False` روش توقف نمایش باشد.
* لینک آنلاین فقط `https` و در صورت نیاز محدود به دامنه‌های مجاز تنظیمات باشد تا open redirect ایجاد نشود.
* index روی `(is_active, display_order)` و در صورت جست‌وجوی ادمین روی `medical_council_code` در نظر گرفته شود.

## ۷. برنامه هفتگی و استثناها

### `DoctorWeeklySchedule`

فیلدها:

* `doctor`, `weekday`, `start_time`, `end_time`.
* `slot_duration_minutes`, `capacity_per_slot`.
* `valid_from`, `valid_until`, `is_active`.
* `created_at`, `updated_at`.

قرارداد روز هفته صریح باشد: مقدار داخلی مطابق Python یعنی Monday=`0` تا Sunday=`6`؛ label فارسی در UI از شنبه تا جمعه مرتب نمایش داده شود.

اعتبارسنجی:

* پایان بعد از شروع، مدت مثبت، ظرفیت حداقل یک و `valid_until >= valid_from`.
* عبور از نیمه‌شب ممنوع.
* برنامه‌های فعال یک پزشک در همان روز و بازه اعتبار نباید هم‌پوشان باشند.
* چون MySQL exclusion constraint ندارد، بررسی هم‌پوشانی فقط به `Model.clean()` محدود نشود؛ ذخیره از service اتمیک انجام و ردیف پزشک قفل شود تا دو درخواست هم‌زمان برنامه متعارض نسازند.

### `DoctorScheduleException`

فیلدها:

* `doctor`, `date`, `exception_type`.
* `start_time`, `end_time`, `slot_duration_minutes`, `capacity_per_slot`.
* `reason`, `is_active`, `created_at`, `updated_at`.

انواع و معنای دقیق:

* `closed_all_day`: تمام برنامه آن روز را حذف می‌کند و نباید ساعت/مدت/ظرفیت داشته باشد.
* `replace`: همه بازه‌های هفتگی آن روز کنار گذاشته می‌شوند و مجموع ردیف‌های `replace` فعال، برنامه آن روز را می‌سازد.
* `extra`: به برنامه نهایی آن روز بازه اضافه می‌کند.

قواعد حل برنامه یک روز:

1. اگر `closed_all_day` فعال باشد، نتیجه خالی است و وجود هم‌زمان `replace` یا `extra` فعال برای همان پزشک/روز خطا است.
2. اگر حداقل یک `replace` فعال باشد، پایه برنامه همان ردیف‌های replace است؛ در غیر این صورت پایه از برنامه هفتگی معتبر می‌آید.
3. ردیف‌های `extra` به پایه افزوده می‌شوند.
4. پس از ادغام، هم‌پوشانی هر دو بازه خطا است؛ سیستم نباید خودسرانه آن‌ها را merge کند.
5. انتهای ناقصی که به اندازه یک مدت نوبت جا ندارد Slot تولید نمی‌کند و در preview ادمین هشدار روشن نمایش داده می‌شود.

ویرایش برنامه یا استثنا فقط آینده را تحت تأثیر قرار دهد. تغییر روز گذشته مجاز نباشد مگر برای superuser و همراه با ثبت audit.

## ۸. مدل و تولید Slot

### `AppointmentSlot`

فیلدها:

* `doctor` با `PROTECT`.
* `public_id`: UUID یکتا برای ارجاع عمومی به Slot؛ شناسه ترتیبی دیتابیس به مرورگر داده نشود.
* `start_at`, `end_at`, `capacity`.
* `state`: `open`, `blocked`, `retired`.
* `block_reason`.
* `source_kind`: `weekly`, `exception`, `manual`.
* `source_reference`: شناسه غیرحساس برای عیب‌یابی، اختیاری.
* `created_at`, `updated_at`.

Constraint و index:

* `UniqueConstraint(doctor, start_at)`.
* Check برای `end_at > start_at` و `capacity >= 1`.
* index ترکیبی `(doctor, state, start_at)` برای availability.
* index روی `start_at` برای commandها و گزارش روزانه.

### تولید Slot

service اصلی:

```text
generate_slots(doctor, date_from, date_to, *, dry_run=False) -> GenerationResult
```

رفتار الزامی:

* بازه تاریخ محدود، timezone تهران و خروجی idempotent باشد.
* نتیجه شامل `created`, `updated_empty`, `unchanged`, `conflicts`, `skipped_past` و هشدار انتهای ناقص باشد.
* Slot جدید ساخته شود؛ Slot موجود و بدون نوبت می‌تواند ظرفیت/پایان/منبعش با تصمیم صریح به‌روزرسانی شود.
* Slot دارای هر نوع نوبت هرگز خودکار حذف یا زمانش تغییر نکند. اختلاف در `conflicts` گزارش و نیازمند تصمیم مدیر باشد.
* Slot آینده‌ای که دیگر در برنامه تولیدشده وجود ندارد، اگر نوبت ندارد `retired` شود؛ اگر نوبت دارد unchanged بماند و هشدار مدیریتی ایجاد شود.
* command با `--doctor`, `--from`, `--to`, `--dry-run` و `--fail-on-conflict` ارائه شود.
* افق rolling پیش‌فرض ۶۰ روز هر شب تولید شود. مشاهده availability نباید lazy write انجام دهد.
* ویرایش برنامه در ادمین ابتدا preview اثر و تعداد conflictها را نشان دهد و سپس تولید مجدد همان بازه آینده را اجرا کند.

## ۹. مدل `Appointment`

فیلدهای پیشنهادی:

* `public_id`: UUID یکتا برای URLهای غیرحساس.
* `slot`: `ForeignKey(PROTECT)`؛ پزشک از `slot.doctor` به دست می‌آید و فیلد FK تکراری `doctor` ذخیره نشود تا ناسازگاری ایجاد نشود.
* `patient`: `ForeignKey(Patient, SET_NULL, null=True, blank=True)`.
* snapshotها: `first_name`, `last_name`, `mobile`, `national_code`, `doctor_name_snapshot`, `scheduled_start_at`, `scheduled_end_at`.
* `tracking_code_hash`: HMAC یکتا و indexشده؛ متن اصلی کد ذخیره نشود.
* `booking_idempotency_hash`: هش token ثبت فرم، اختیاری و یکتا، برای جلوگیری از ایجاد دو نوبت با double-submit.
* `status`: `pending`, `confirmed`, `rejected`, `cancelled_by_patient`, `cancelled_by_admin`, `completed`, `no_show`.
* `patient_note`, `admin_note`, `cancellation_reason` با حداکثر طول مشخص.
* `requested_at`, `confirmed_at`, `rejected_at`, `cancelled_at`, `completed_at`.
* `confirmed_by`: کاربر ادمین، `SET_NULL`.
* `status_version`: عدد افزایشی برای idempotency پیامک و جلوگیری از update گمشده.
* `created_at`, `updated_at`.

نکات طراحی:

* `scheduled_start_at/end_at` snapshot زمان فعلی نوبت‌اند و هنگام جابه‌جایی همراه با `slot` عوض می‌شوند. نام پزشک snapshot برای حفظ تاریخچه گزارش است.
* وضعیت پیامک روی Appointment با چند Boolean نگهداری نشود؛ منبع حقیقت، outbox بخش ۱۸ است. در صورت نیاز selector می‌تواند آخرین وضعیت هر نوع پیامک را annotate کند.
* indexهای اصلی: `(slot, status)`, `(mobile, status)`, `(status, scheduled_start_at)` و `tracking_code_hash` یکتا. `booking_idempotency_hash` نیز nullable و unique باشد؛ رفتار چند `NULL` در MySQL staging با migration/test تأیید شود.
* constraintهای ساده روی طول موبایل/کد ملی در فرم و service اعمال شوند؛ وابستگی کامل به constraintهای regex دیتابیس ایجاد نشود.
* حذف نوبت از ادمین غیرفعال باشد؛ اصلاح با transition و audit انجام شود.

## ۱۰. ماشین وضعیت و ممیزی

### انتقال‌های مجاز

| مبدأ | مقصدهای مجاز | ظرفیت پس از انتقال | توضیح |
|---|---|---:|---|
| `pending` | `confirmed` | اشغال | تأیید دستی یا خودکار |
| `pending` | `rejected` | آزاد | همراه علت اختیاری/الزامی طبق تنظیم |
| `pending` | `cancelled_by_patient` | آزاد | فقط در مهلت مجاز |
| `pending` | `cancelled_by_admin` | آزاد | همراه علت مدیریتی |
| `confirmed` | `completed` | آزاد | پس از شروع/پایان نوبت |
| `confirmed` | `no_show` | آزاد | پس از زمان نوبت |
| `confirmed` | `cancelled_by_patient` | آزاد | فقط پیش از deadline |
| `confirmed` | `cancelled_by_admin` | آزاد | همراه علت |

`rejected`, هر دو نوع `cancelled`, `completed` و `no_show` terminal هستند. بازگرداندن terminal به وضعیت فعال در نسخه اول ممنوع است؛ مدیر برای اصلاح باید نوبت جدید با پیوند audit ایجاد کند.

جابه‌جایی یک status نیست. نوبت `pending` یا `confirmed` می‌تواند به Slot جدید منتقل شود و همان status را حفظ کند. نوبت terminal جابه‌جا نمی‌شود.

### `AppointmentAuditEvent`

برای هر ایجاد، transition، جابه‌جایی، retry پیامک و ویرایش حساس یک رویداد ثبت شود:

* `appointment`, `event_type`, `from_status`, `to_status`.
* `old_slot`, `new_slot`.
* `actor_user` یا `actor_kind` (`patient`, `admin`, `system`).
* `reason`, `created_at`.
* `metadata` فقط برای داده فنی غیرحساس؛ نام/موبایل/کد ملی در آن تکرار نشود.

این مدل append-only و در ادمین read-only باشد.

## ۱۱. تطبیق با `Patient`

ورودی‌ها ابتدا با validator مشترک normalize شوند. منطق uniqueness مخصوص فرم ثبت‌نام از منطق صحت فرمت جدا شود؛ فرم نوبت نباید validator «قبلاً ثبت شده» را reuse کند.

الگوریتم اتصال:

1. بیمار با موبایل و بیمار با کد ملی جداگانه خوانده شوند.
2. اگر هر دو به یک Patient اشاره دارند، `appointment.patient` به او متصل شود.
3. اگر یکی وجود دارد و دیگری وجود ندارد یا مشخصات به دو Patient متفاوت اشاره دارند، ثبت متوقف شود؛ پیام عمومی فارسی نمایش و جزئیات فقط در لاگ امن سرور ثبت شود.
4. اگر هیچ‌کدام وجود ندارد، نوبت با snapshot و `patient=NULL` ثبت شود و Patient جدید خودکار ساخته نشود.

متن عمومی تعارض نباید مشخص کند کدام شناسه در سامانه موجود است: «اطلاعات واردشده با سوابق موجود مطابقت ندارد؛ لطفاً اطلاعات را بررسی کنید یا با درمانگاه تماس بگیرید.»

اگر در آینده تصمیم گرفته شد رزرو، Patient هم ایجاد کند، این کار باید با service صریح و سیاست واحد پیامک انجام شود؛ استفاده مستقیم از `Patient.objects.create()` باعث ارسال هم‌زمان پیامک ثبت‌نام فعلی و پیامک نوبت می‌شود و مجاز نیست.

## ۱۲. سرویس‌های دامنه

APIهای اصلی service layer:

```text
book_appointment(slot_id, patient_data, *, request_context=None)
confirm_appointment(appointment_id, *, actor, expected_version=None)
reject_appointment(appointment_id, *, actor, reason, expected_version=None)
cancel_by_patient(appointment_id, *, authorization, reason="")
cancel_by_admin(appointment_id, *, actor, reason)
reschedule_appointment(appointment_id, new_slot_id, *, actor, reason, expected_version=None)
complete_appointment(appointment_id, *, actor)
mark_no_show(appointment_id, *, actor)
```

هر service:

* ورودی normalizeشده را دوباره در مرز دامنه اعتبارسنجی کند.
* transaction کوتاه داشته باشد.
* `status_version` مورد انتظار را در تغییرات ادمین بررسی کند تا overwrite هم‌زمان رخ ندهد.
* Appointment و AuditEvent را در یک transaction ذخیره کند.
* پیام لازم را به‌صورت outbox row در همان transaction صف کند.
* exceptionهای دامنه با code پایدار و پیام فارسی مناسب برگرداند؛ view متن خطای دیتابیس را نمایش ندهد.
* idempotency عملیات تکراری را مشخص کند؛ مثلاً تأیید دوباره confirmed خطای مخرب ندهد و پیامک تکراری صف نکند.

## ۱۳. رزرو اتمیک و کنترل هم‌زمانی

ترتیب `book_appointment()`:

1. داده‌ها normalize و فرمت نام، موبایل، کد ملی، متن توضیح و پذیرش قوانین بررسی شود.
2. transaction اتمیک آغاز شود.
3. Slot با `select_for_update()` خوانده شود.
4. `state=open`، آینده‌بودن، افق رزرو، حداقل lead time و فعال‌بودن پزشک دوباره بررسی شود.
5. Patient طبق بخش ۱۱ تطبیق داده شود.
6. تعداد Appointmentهای همان Slot با status در `pending/confirmed` و index `(slot,status)` شمرده شود.
7. duplicate فعال برای همان هویت و Slot و overlap زمانی بررسی شود.
8. اگر ظرفیت باقی است، کد پیگیری امن ساخته، HMAC آن ذخیره و Appointment/AuditEvent ایجاد شود.
9. حالت auto-confirm در همان transaction تعیین و timestampهای مربوط ثبت شود.
10. outbox پیام «درخواست ثبت شد» یا «تأیید شد» با dedup key یکتا ایجاد شود.
11. transaction commit شود؛ فقط پس از آن می‌توان worker را به‌شکل best-effort بیدار کرد.

نکات:

* قفل Slot تمام رزروهای یک ساعت را serialize می‌کند و مانع overbooking در MySQL/InnoDB می‌شود.
* شمارنده denormalized ظرفیت در نسخه اول نگهداری نشود تا drift ایجاد نشود؛ query شمارش با index و ظرفیت کم هر Slot کافی است.
* در جابه‌جایی، Slot قبلی و جدید بر اساس `(doctor_id, start_at, id)` مرتب و با همان ترتیب قفل شوند تا احتمال deadlock کم شود.
* deadlock یا lock timeout دیتابیس حداکثر چند بار با backoff کوتاه و فقط دور کل transaction retry شود؛ هیچ تماس خارجی در retry نباشد.
* تست هم‌زمانی واقعی روی MySQL و connectionهای مستقل اجرا شود. عبور تست SQLite اثبات ایمنی هم‌زمانی نیست.

## ۱۴. جلوگیری از نوبت تکراری

هویت رزرو برای بیمار متصل، `patient_id` و برای بیمار snapshot، ترکیب normalizeشده `mobile + national_code` است.

نسخه اول این موارد را رد کند:

* نوبت `pending/confirmed` دیگر برای همان Slot و همان هویت.
* نوبت `pending/confirmed` با بازه زمانی هم‌پوشان برای همان هویت، حتی نزد پزشک دیگر.
* ارسال دوباره همان POST با idempotency key معتبر.

فرم رزرو یک idempotency token تصادفی و کوتاه‌عمر در session داشته باشد. service نسخه HMAC آن را در `booking_idempotency_hash` ثبت کند تا double-click یا retry مرورگر دو نوبت نسازد؛ در تکرار معتبر، نتیجه همان Appointment قبلی برگردد. این token نباید جای کنترل ظرفیت و duplicate دیتابیس را بگیرد.

## ۱۵. رابط عمومی و قرارداد URL

مسیرهای پیشنهادی:

* `GET /appointments/`: انتخاب پزشک و شروع فرایند.
* `GET /appointments/availability/?doctor=<uuid>&date=<YYYY-MM-DD>`: Slotهای روز.
* `POST /appointments/book/`: ثبت نهایی.
* `GET /appointments/success/<public_id>/`: فقط با مجوز کوتاه‌عمر session؛ بدون کد پیگیری در query string.
* `GET,POST /appointments/status/`: فرم و بررسی وضعیت.
* `GET /appointments/status/<public_id>/`: فقط پس از احراز موفق در همان session.
* `POST /appointments/<public_id>/cancel/`: لغو با CSRF و authorization session.

### قرارداد availability

ورودی تاریخ Gregorian استاندارد و فقط از فهرست روزهای تولیدشده توسط سرور باشد؛ UI می‌تواند label شمسی نشان دهد. پاسخ نمونه مفهومی:

```json
{
  "date": "2026-08-10",
  "date_label": "۱۴۰۵/۰۵/۱۹",
  "slots": [
    {
      "id": "opaque-public-value",
      "start": "16:00",
      "end": "16:20",
      "availability": "available"
    }
  ]
}
```

* فقط روزی در افق مجاز پذیرفته شود و تعداد روز/پزشک در یک درخواست محدود باشد.
* ظرفیت دقیق و تعداد بیماران برگردانده نشود؛ در صورت نیاز فقط `available` یا `few_left` نمایش داده شود.
* query در یک رفت‌وبرگشت با conditional `Count` انجام شود و N+1 نداشته باشد.
* پاسخ status دیگر کاربران، یادداشت‌ها و شناسه ترتیبی را افشا نکند.
* cache عمومی طولانی استفاده نشود. در نسخه اول query بهینه بدون cache ترجیح دارد؛ حتی در صورت cache کوتاه، رزرو باید دوباره ظرفیت را بررسی کند.

### تجربه بدون JavaScript

فرم server-rendered باید بتواند پزشک، روز و Slot را مرحله‌ای انتخاب کند. JavaScript enhancement:

* skeleton و retry برای availability.
* جلوگیری ظاهری از double submit، در کنار idempotency سرور.
* focus روی خطا و `aria-live` برای پیام‌ها.
* نمایش تاریخ شمسی و ساعت با ارقام فارسی، ولی valueهای canonical سرور تغییر نکنند.

متن‌ها:

* تکمیل ظرفیت: «این ساعت لحظاتی پیش تکمیل شد؛ لطفاً ساعت دیگری را انتخاب کنید.»
* ثبت دستی: «درخواست نوبت شما ثبت شد و پس از بررسی درمانگاه، نتیجه با پیامک اطلاع داده می‌شود.»
* تأیید خودکار: «نوبت شما تأیید شد. لطفاً در تاریخ و ساعت اعلام‌شده حضور داشته باشید.»

کد پیگیری در صفحه موفقیت یک‌بار، با دکمه copy و هشدار نگهداری نمایش داده شود و در URL، analytics، log خطا یا referrer قرار نگیرد.

## ۱۶. پیگیری و لغو امن توسط بیمار

کد پیگیری با `secrets` و alphabet بدون نویسه‌های مشابه ساخته شود؛ حداقل ۸۰ بیت entropy داشته و برای خوانایی گروه‌بندی شود. سرور پس از normalize، `HMAC(APPOINTMENT_HMAC_SECRET, "tracking:" + code)` را محاسبه و با `tracking_code_hash` و موبایل normalizeشده query کند. secret مستقل و پایدار باشد؛ تغییر آن همه کدهای قبلی را نامعتبر می‌کند و بنابراین rotation فقط با key-version/key-ring و migration برنامه‌ریزی‌شده مجاز است.

جریان پیگیری:

1. کاربر موبایل و کد را با POST ارسال می‌کند.
2. rate limit پیش از query اصلی بررسی می‌شود.
3. پاسخ ناموفق مشخص نمی‌کند موبایل یا کد کدام درست بوده است.
4. موفقیت، مجوز کوتاه‌عمر و bound به session برای همان `public_id` ثبت می‌کند.
5. صفحه نتیجه فقط داده لازم: پزشک، تاریخ، ساعت، وضعیت فارسی، راهنمای حضور و امکان لغو را نشان می‌دهد.
6. لغو با POST، CSRF، مجوز session و بررسی مجدد deadline در service انجام می‌شود.

برای rate limit به حافظه process یا session تنها اتکا نشود. مدل کم‌حجم/سازوکار پایدار با کلیدهای HMACشده برای bucket زمانی نگهداری شود؛ raw mobile و raw IP ذخیره نشوند. نمونه سیاست اولیه:

* حداکثر ۵ شکست در ۱۵ دقیقه برای ترکیب IP هش‌شده و موبایل هش‌شده.
* حداکثر ۲۰ تلاش در ساعت برای هر IP هش‌شده.
* پس از موفقیت، counter شکست همان ترکیب پاک یا منقضی شود.
* رویدادها حداکثر ۲۴ ساعت نگهداری و با command پاک‌سازی شوند.

برای جلوگیری از ارتباط‌پذیری ناخواسته hashها، ورودی HMAC هر کاربرد prefix جدا داشته باشد (`tracking:`, `mobile-rate:`, `ip-rate:`, `idempotency:`)، حتی اگر secret پایه مشترک است.

مهلت لغو با `APPOINTMENT_PATIENT_CANCEL_BEFORE_HOURS` نسبت به `scheduled_start_at` و timezone تهران محاسبه شود. تغییر ساعت سیستم یا تاریخ نمایش شمسی نباید در تصمیم دخالت کند.

## ۱۷. Django Admin و permissionها

permissionهای سفارشی:

* `generate_slots`
* `confirm_appointment`
* `reject_appointment`
* `cancel_appointment`
* `reschedule_appointment`
* `retry_appointment_sms`
* `export_appointment_data`
* `view_sensitive_appointment_data`

صفحه Doctor:

* وضعیت، ترتیب، مدت، ظرفیت، auto-confirm، قیمت و لینک آنلاین.
* inline برنامه هفتگی با اعتبارسنجی overlap.
* preview تقویم آینده و دکمه تولید ۷/۱۴/۳۰/۶۰ روزه با نتیجه conflict.

صفحه Slot:

* فیلتر پزشک، روز، state و منبع.
* نمایش ظرفیت، اشغال‌شده و باقی‌مانده با annotation؛ نه query جدا برای هر ردیف.
* block/unblock فقط با service؛ Slot دارای نوبت با هشدار واضح.
* حذف مستقیم غیرفعال.

صفحه Appointment:

* `list_select_related` برای Slot، Doctor، Patient و کاربر تأییدکننده.
* نمایش public reference، بیمار ماسک‌شده، پزشک، زمان شمسی تهران، وضعیت، آخرین وضعیت پیامک و زمان درخواست.
* فیلتر پزشک، روز، status، پیامک و بازه ثبت؛ جست‌وجوی نام، موبایل، کد ملی و public reference.
* جست‌وجوی کد پیگیری فقط exact باشد: ورودی normalize و HMAC شود؛ متن خام کد در لیست قابل نمایش نیست.
* actionهای تأیید، رد، لغو، انجام و عدم مراجعه ابتدا queryset را validate و صفحه تأیید با تعداد قابل اجرا/ردشده نشان دهند.
* جابه‌جایی فرم اختصاصی داشته باشد و فقط Slotهای دارای ظرفیت را نشان دهد؛ service در لحظه ذخیره دوباره ظرفیت را کنترل کند.
* retry پیامک فقط outbox جدید با dedup/retry policy بسازد و پیام موفق قبلی را ناخواسته تکرار نکند.
* `list_per_page` محدود و export به‌صورت stream یا محدودشده باشد.

موبایل و کد ملی برای کاربر بدون permission به‌شکل ماسک‌شده نمایش داده شوند. permission فقط در template پنهان‌سازی نشود و در queryset/export/action نیز enforce شود.

## ۱۸. معماری پایدار پیامک

### توسعه sender کاوه‌نگار

تابع عمومی داخلی از `token`, `token2`, `token3` پشتیبانی کند و APIهای فعلی ثبت‌نام/انجام‌شد را نشکند. نام بیمار طبق قاعده پروژه با جایگزینی فاصله‌ها با `_` ساخته شود. تاریخ و ساعت از snapshot نوبت و timezone تهران بیایند.

تنظیمات template:

* `KAVENEGAR_APPOINTMENT_REQUEST_TEMPLATE`
* `KAVENEGAR_APPOINTMENT_CONFIRM_TEMPLATE`
* `KAVENEGAR_APPOINTMENT_RESCHEDULE_TEMPLATE`
* `KAVENEGAR_APPOINTMENT_CANCEL_TEMPLATE`
* `KAVENEGAR_APPOINTMENT_REMINDER_TEMPLATE`

قرارداد tokenها پیش از ساخت template در پنل کاوه‌نگار ثابت شود:

| نوع پیام | `token` | `token2` | `token3` |
|---|---|---|---|
| درخواست pending | نام بیمار | کد پیگیری | وضعیت کوتاه «درانتظار» |
| تأیید | نام بیمار | تاریخ شمسی | ساعت تهران |
| جابه‌جایی | نام بیمار | تاریخ شمسی جدید | ساعت جدید |
| لغو | نام بیمار | تاریخ شمسی نوبت | ساعت نوبت |
| یادآوری | نام بیمار | تاریخ شمسی | ساعت تهران |

اگر نام پزشک باید در متن بیاید، در خود template ثابت باشد یا پس از بررسی محدودیت‌های Verify Lookup کاوه‌نگار قرارداد دیگری تصویب شود؛ service نباید بسته به صفحه، معنای `token2/token3` را تغییر دهد.

اگر template یک نوع پیام خالی باشد، عملیات اصلی موفق بماند، outbox آن نوع ساخته نشود و هشدار configuration در admin/system check دیده شود.

### `AppointmentSMSOutbox`

این مدل هم صف پایدار و هم لاگ تلاش‌هاست:

* `appointment`, `message_type`, `template`.
* snapshot مقصد و توکن‌ها: `mobile`, `token`, `token2`, `token3`.
* `dedup_key`: یکتا، شامل appointment، نوع پیام و `status_version` یا revision جابه‌جایی.
* `status`: `queued`, `processing`, `succeeded`, `retryable`, `dead`.
* `attempt_count`, `next_attempt_at`, `locked_until`, `locked_by`.
* `provider_message_id`, `provider_response_sanitized`, `last_error_code`.
* `created_at`, `last_attempt_at`, `sent_at`.

نکات امنیتی:

* response خام ممکن است داده حساس یا جزئیات provider داشته باشد؛ فقط بخش allowlistشده و محدود ذخیره شود.
* exception کامل و API key هرگز در مدل/ادمین ذخیره نشود.
* موبایل و token نام داده حساس‌اند و retention/permission بخش ۲۳ روی آن‌ها اعمال شود.

### worker بدون Celery

`process_appointment_sms --limit=N`:

1. ردیف‌های موعدرسیده را در transaction کوتاه claim و lease کند.
2. transaction بسته شود.
3. تماس کاوه‌نگار با timeout انجام شود.
4. نتیجه در transaction کوتاه ثبت شود.
5. خطای موقت با exponential backoff و jitter تا سقف تلاش retry شود؛ خطای پیکربندی یا پاسخ قطعی به `dead` برود.
6. lease منقضی‌شده پس از crash قابل بازیابی باشد.

unique `dedup_key` از پیام تکراری در اجرای هم‌زمان cron جلوگیری می‌کند. اجرای daemon thread فعلی، اگر reuse شد، فقط worker را زودتر صدا می‌زند؛ cron هر دقیقه تضمین بازیابی صف را فراهم می‌کند.

هیچ ادعای «ارسال دقیقاً یک‌بار» مطرح نشود، چون شبکه ممکن است بعد از پذیرش provider و پیش از ثبت پاسخ قطع شود. هدف، at-least-once کنترل‌شده همراه dedup داخلی و ثبت وضعیت نامطمئن است.

## ۱۹. یادآوری نوبت

دو command جدا باشد:

* `queue_appointment_reminders`: فقط نوبت‌های confirmed در پنجره زمانی را پیدا و outbox یکتا ایجاد می‌کند.
* `process_appointment_sms`: ارسال همه پیام‌های صف، از جمله reminder، را انجام می‌دهد.

قواعد:

* پنجره با `APPOINTMENT_REMINDER_HOURS` و tolerance مشخص محاسبه شود، برای مثال ۲۴ ساعت قبل با پنجره اجرای ۱۰ دقیقه‌ای.
* dedup key یادآوری شامل appointment و revision زمان باشد؛ پس از جابه‌جایی، یادآوری زمان قبلی ارسال نشود.
* پیش از claim یا ارسال، وضعیت و زمان فعلی نوبت دوباره بررسی شود تا پیام نوبت لغوشده فرستاده نشود.
* command idempotent، دارای `--dry-run`، summary و exit code قابل مانیتور باشد.
* scheduler داخل process وب اجرا نشود؛ cron/سرویس زمان‌بندی‌شده محیط میزبانی استفاده شود.

## ۲۰. ویزیت آنلاین

کارت ویزیت آنلاین در صفحه انتخاب، نبود Slot نزدیک، موفقیت و پیگیری قابل نمایش باشد:

* متن: «اگر مراجعه حضوری ضروری نیست، ویزیت آنلاین می‌تواند سریع‌تر و مقرون‌به‌صرفه‌تر باشد.»
* هشدار روشن: «در علائم اورژانسی از خدمات فوریت‌های پزشکی استفاده کنید.»
* قیمت فقط وقتی نمایش داده شود که مقدار واقعی و واحد ریال مشخص است.
* درصد/مبلغ صرفه‌جویی فقط با وجود هر دو قیمت و محاسبه سرور نمایش داده شود.
* مقصد ابتدا `Doctor.online_visit_url` و سپس `ONLINE_VISIT_URL` باشد.
* CTA به redirect داخلی allowlistشده برود تا تغییر مقصد نیازمند اصلاح template نباشد و open redirect ایجاد نشود.

رویدادهای analytics فقط `cta_location`, `page_type` و `doctor_public_id` را داشته باشند. کلیک را می‌توان شمرد، اما کد پیگیری، موبایل، نام، کد ملی، تاریخ نوبت و علت مراجعه ممنوع‌اند.

## ۲۱. تاریخ شمسی و timezone

* `TIME_ZONE=Asia/Tehran`, `USE_TZ=True` حفظ شود.
* دیتابیس datetime aware ذخیره کند؛ مقایسه با `timezone.now()` انجام شود.
* روز برنامه با تبدیل زمان به تهران تعیین شود، نه timezone سرور سیستم‌عامل.
* نمایش عمومی، SMS، admin و PDF شمسی و ساعت تهران باشند.
* API value canonical داشته باشد؛ label شمسی جدا باشد.
* helper فعلی `patients/datetime.py` برای date-only و اعتبار کامل اسفند/سال کبیسه تست و در صورت نیاز اصلاح شود.
* تست مرز نیمه‌شب، پایان سال شمسی، اسفند کبیسه، زمان دقیق deadline لغو و Slotهای ابتدا/انتهای روز نوشته شود.

ایران در حال حاضر تغییر ساعت فصلی ندارد، اما طراحی نباید offset ثابت `+03:30` را hard-code کند؛ همیشه zoneinfo تهران استفاده شود.

## ۲۲. کارایی و ظرفیت عملیاتی

اصول نسخه اول:

* availability فقط Slotهای یک پزشک و یک روز را با index `(doctor,state,start_at)` و یک conditional count بخواند.
* صفحه ادمین از `select_related`, annotation و pagination استفاده کند و N+1 نداشته باشد.
* تراکنش رزرو فقط queryهای لازم را اجرا کند و هیچ I/O شبکه‌ای نداشته باشد.
* افق تولید Slot محدود باشد؛ تولید نامحدود چندساله ممنوع.
* گزارش‌های بزرگ و PDF سقف ردیف مشابه `VISIT_REPORT_PDF_MAX_EVENTS` داشته باشند.
* cache پیش‌فرض برای availability لازم نیست. ابتدا query budget اندازه‌گیری شود؛ cache فقط با invalidation/version روشن و TTL کوتاه افزوده شود.
* endpointها pagination/limit و حداکثر بازه تاریخ داشته باشند.
* indexهای واقعی با `EXPLAIN` روی MySQL و حجم نمونه بررسی شوند؛ index اضافه بدون query مصرف‌کننده ایجاد نشود.

اهداف اولیه قابل اندازه‌گیری در محیط staging با داده نمونه:

* availability حداکثر ۳ query دیتابیس و بدون N+1.
* ثبت موفق نوبت، بدون ارسال پیامک، حداکثر ۱۲ query هدف‌گذاری شود.
* p95 availability زیر ۳۰۰ms و p95 ثبت نوبت زیر ۷۰۰ms در شبکه داخلی سرور و بار متعارف هدف باشد؛ پس از مشاهده زیرساخت واقعی بازتنظیم شود.
* دو رزرو هم‌زمان برای آخرین ظرفیت: دقیقاً یکی موفق شود.

## ۲۳. امنیت، حریم خصوصی و نگهداری داده

* همه mutationها POST و CSRF-protected باشند؛ GET هیچ تغییری ایجاد نکند.
* خروجی JSON با headerهای مناسب و بدون cache برای status/success باشد.
* `Referrer-Policy` مناسب روی صفحات دارای public_id اعمال شود.
* نام و note در template autoescape شوند؛ HTML خام بیمار پذیرفته نشود.
* خطاهای IntegrityError/Deadlock به پیام عمومی تبدیل و جزئیات فقط server-side log شوند.
* کد پیگیری خام، POST body، موبایل، کد ملی و note در log اپلیکیشن نوشته نشوند.
* analytics query string صفحات حساس خالی بماند؛ مسیر دارای tracking code نباشد.
* export فقط برای permission مجاز، با حداقل ستون، عنوان «محرمانه» و ثبت audit انجام شود.
* backup و دسترسی دیتابیس مطابق داده سلامت محدود شود.

سیاست اولیه retention که باید پیش از اجرا تأیید شود:

* Appointment و AuditEvent: مطابق نیاز قانونی/عملیاتی درمانگاه؛ حذف کور خودکار ممنوع.
* outbox response/error: ۹۰ روز؛ سپس پاک‌سازی جزئیات فنی و در صورت نیاز حفظ شمارنده تجمیعی.
* rate-limit/security bucket: حداکثر ۲۴ ساعت.
* export تولیدشده: ترجیحاً streaming؛ اگر فایل موقت ساخته شد پس از پاسخ حذف شود.

## ۲۴. تنظیمات جدید و system check

تنظیمات پیشنهادی با default امن:

```text
APPOINTMENTS_ENABLED=False
APPOINTMENT_AUTO_CONFIRM=False
APPOINTMENT_BOOKING_HORIZON_DAYS=60
APPOINTMENT_MIN_LEAD_MINUTES=120
APPOINTMENT_PATIENT_CANCEL_BEFORE_HOURS=12
APPOINTMENT_REMINDER_HOURS=24
APPOINTMENT_SMS_MAX_ATTEMPTS=5
APPOINTMENT_SMS_LEASE_SECONDS=120
APPOINTMENT_STATUS_MAX_FAILURES=5
APPOINTMENT_STATUS_WINDOW_MINUTES=15
APPOINTMENT_HMAC_SECRET=
ONLINE_VISIT_URL=https://medogram.ir
ONLINE_VISIT_ALLOWED_HOSTS=medogram.ir
KAVENEGAR_APPOINTMENT_REQUEST_TEMPLATE=
KAVENEGAR_APPOINTMENT_CONFIRM_TEMPLATE=
KAVENEGAR_APPOINTMENT_RESCHEDULE_TEMPLATE=
KAVENEGAR_APPOINTMENT_CANCEL_TEMPLATE=
KAVENEGAR_APPOINTMENT_REMINDER_TEMPLATE=
```

تمام عددها با helper امن settings parse و محدود شوند. Django system check در deployment این موارد را کنترل کند:

* فعال بودن سامانه بدون پزشک/برنامه/Slot آینده هشدار دهد.
* templateهای لازم و API key در حالت فعال بررسی شوند.
* `APPOINTMENT_HMAC_SECRET` در حالت فعال الزامی، غیرپیش‌فرض و مستقل از مقدار نمونه مخزن باشد.
* مقصد آنلاین خارج از allowlist خطا دهد.
* SQLite در `DEBUG=False` و `APPOINTMENTS_ENABLED=True` هشدار شدید یا خطا دهد.
* افق، lead time، مهلت لغو و تعداد retry نامعتبر رد شوند.

`.env.example` فقط مقدار نمونه و README روش cron، تولید Slot، worker و recovery را مستند کند.

## ۲۵. گزارش و پایش

گزارش روزانه/هفتگی بر اساس snapshot زمان نوبت و timezone تهران:

* تعداد درخواست، تأیید، رد، لغو بیمار/مدیر، completed و no-show.
* ظرفیت کل open، ظرفیت رزروشده و نرخ پرشدن برای هر پزشک.
* نوبت‌های امروز و فردا.
* میانگین/میانه زمان درخواست تا تأیید.
* پیام‌های queued، retryable، dead و succeeded برحسب نوع.
* conflictهای تولید Slot و Slotهای دارای نوبت که از برنامه جدید خارج شده‌اند.

ملاحظات:

* تعریف denominator نرخ‌ها در UI نوشته شود؛ Slot بازنشسته در ظرفیت عرضه‌شده شمرده نشود.
* CSV با BOM و زمان شمسی مشابه گزارش فعلی؛ PDF با helperهای RTL/فونت فعلی.
* گزارش تجمیعی queryهای محدود داشته باشد و recent rows pagination شود.
* worker/cron summary شامل زمان اجرا، تعداد claim/success/retry/dead باشد و روی dead یا conflict exit/status قابل هشدار بدهد.

## ۲۶. تست‌های ضروری

### مدل و برنامه‌ریزی

* constraint زمان، ظرفیت، روز، validity و لینک آنلاین.
* overlap برنامه هفتگی با هم‌پوشانی تاریخ اعتبار.
* اولویت `closed_all_day`, `replace`, `extra` و تعارض آن‌ها.
* نیمه‌باز بودن بازه‌ها و عدم overlap در مرز برابر.
* تولید idempotent، انتهای ناقص، retire بازه خالی و حفظ بازه دارای نوبت.
* dry-run بدون write و گزارش conflict دقیق.

### رزرو و هم‌زمانی

* رزرو pending و auto-confirm.
* رد Slot گذشته، خارج افق، داخل lead time، blocked/retired و پزشک غیرفعال.
* ظرفیت ۱ و بیشتر، duplicate و overlap هویتی.
* تطبیق Patient برای چهار حالت: هر دو یک نفر، فقط یکی موجود، دو نفر متفاوت، هیچ‌کدام.
* اثبات اینکه Patient جدید و پیامک ثبت‌نام ناخواسته ساخته نمی‌شود.
* idempotency double-click.
* `TransactionTestCase` با connectionهای مستقل روی MySQL برای آخرین ظرفیت، deadlock retry و جابه‌جایی متقاطع.

### گردش وضعیت

* تمام transitionهای مجاز و غیرمجاز جدول.
* ثبت actor، timestamp، reason، version و AuditEvent.
* آزادسازی فوری ظرفیت پس از رد/لغو/تکمیل/no-show.
* جابه‌جایی pending/confirmed، منع terminal و حفظ status.
* stale `expected_version` و جلوگیری از overwrite.

### پیگیری و امنیت

* entropy/فرمت کد، ذخیره‌نشدن متن خام و جست‌وجوی HMAC.
* پاسخ یکسان برای موبایل یا کد اشتباه.
* rate limit ترکیبی، expiry و عدم ذخیره raw identifier.
* session authorization، انقضا، CSRF و deadline لغو.
* نبود داده حساس در URL، analytics، log و metadata.

### پیامک و outbox

* ایجاد outbox در همان transaction و نبود آن پس از rollback.
* template/token/date/time صحیح و timezone تهران.
* dedup در تأیید یا اجرای هم‌زمان worker.
* lease، recovery پس از crash، timeout، retry/backoff و dead-letter.
* عدم rollback عملیات نوبت در خطای پیامک.
* یادآوری idempotent و لغو reminder قدیمی پس از جابه‌جایی.
* sanitize پاسخ provider و عدم نشت API key.

### view، API و UI

* فارسی، RTL، mobile، keyboard و screen reader basics.
* مسیر کامل بدون JavaScript.
* قرارداد availability، limit تاریخ، نبود N+1 و عدم افشای ظرفیت/بیمار.
* تکمیل ظرفیت بین مشاهده و POST با پیام فارسی صحیح.
* صفحه success فقط با session و بدون tracking code در URL.
* کارت آنلاین با/بدون قیمت و allowlist مقصد.

### admin و گزارش

* permission هر action و masking در list/detail/export.
* preview اکشن bulk و اجرای جزئی امن.
* query budget صفحات فهرست.
* CSV/PDF فارسی، محدودیت ردیف و تاریخ تهران.

تست‌های `transaction.on_commit` فعلی در صورت reuse با `captureOnCommitCallbacks()` یا `TransactionTestCase` نوشته شوند. تست موفق روی SQLite جای تست concurrency در MySQL را نگیرد.

## ۲۷. migration، استقرار و rollback

### ترتیب migration

1. `Doctor`, برنامه هفتگی و استثناها.
2. `AppointmentSlot` و constraint/indexها.
3. `Appointment` و `AppointmentAuditEvent`.
4. `AppointmentSMSOutbox` و مدل rate limit.
5. custom permissionها.
6. در صورت نیاز data migration فقط برای پزشک اولیه و بدون هیچ داده بیمار/کلید.

### انتشار مرحله‌ای

1. deploy کد و migration با `APPOINTMENTS_ENABLED=False`.
2. اجرای `manage.py check --deploy` و تست روی MySQL staging.
3. ساخت پزشک، برنامه و استثنا در ادمین.
4. اجرای dry-run تولید Slot، بررسی conflict و سپس تولید واقعی ۶۰ روز.
5. تنظیم templateهای کاوه‌نگار و تست sandbox/شماره مجاز.
6. راه‌اندازی cron تولید Slot، queue reminder و worker outbox.
7. smoke test رزرو، تأیید، پیامک، پیگیری، لغو و جابه‌جایی.
8. فعال‌کردن feature flag ابتدا برای staff یا مسیر غیرلینک‌شده، سپس عمومی.
9. مانیتور dead SMS، خطای ظرفیت، latency و conflict در ۴۸ ساعت اول.

### rollback

* rollback اصلی با `APPOINTMENTS_ENABLED=False` انجام شود؛ داده و migration نوبت‌های واقعی reverse نشوند.
* cron/worker پس از غیرفعال‌سازی رابط، با تصمیم روشن متوقف یا فقط صف موجود را تخلیه کند.
* Slotها و Appointmentها حذف نشوند.
* در release ناسازگار، ابتدا کد backward-compatible deploy و سپس migration انجام شود.

## ۲۸. فازهای اجرا و خروجی هر فاز

### فاز ۰ ـ تصمیم و زیرساخت

* تأیید تصمیم‌های بخش ۲۹، feature flag، settingها و system check.
* معیار خروج: تصمیم مبهم کسب‌وکاری باقی نمانده و MySQL staging آماده است.

### فاز ۱ ـ هسته برنامه و ظرفیت

* مدل Doctor/Schedule/Exception/Slot، preview و generate command.
* معیار خروج: تولید ۶۰ روز idempotent، conflict report و تست برنامه‌ها سبز.

### فاز ۲ ـ رزرو و گردش وضعیت

* Appointment/Audit، serviceها، قفل ظرفیت، Patient matching و تست concurrency MySQL.
* معیار خروج: تست آخرین ظرفیت همیشه یک برنده دارد و transition خارج service ممکن نیست.

### فاز ۳ ـ ادمین عملیاتی

* مدیریت برنامه، Slot، نوبت، جابه‌جایی، permission و masking.
* معیار خروج: مدیر بدون shell چرخه کامل روزانه را انجام می‌دهد.

### فاز ۴ ـ رابط بیمار

* availability، فرم، success، status، لغو و UX بدون JavaScript.
* معیار خروج: جریان موبایل/RTL، امنیت session و rate limit تست شده است.

### فاز ۵ ـ پیامک پایدار

* sender چندتوکنی، outbox، worker، reminder، retry و مانیتورینگ.
* معیار خروج: قطع آزمایشی provider عملیات را خراب نمی‌کند و پیام retry می‌شود.

### فاز ۶ ـ آنلاین، گزارش و سخت‌سازی

* CTA آنلاین، analytics امن، CSV/PDF، query budget، accessibility و deployment docs.
* معیار خروج: معیارهای پذیرش بخش ۳۰ و smoke test staging کامل‌اند.

## ۲۹. تصمیم‌های کسب‌وکاری لازم پیش از کدنویسی

این موارد باید مقدار مشخص داشته باشند؛ default پیشنهادی داخل پرانتز است:

1. تأیید نوبت دستی است یا خودکار؟ (دستی، با override برای هر پزشک)
2. `pending` تا چه مدت ظرفیت را نگه دارد؟ (بدون انقضای خودکار در نسخه اول؛ گزارش pending قدیمی برای مدیر)
3. حداقل فاصله رزرو تا مراجعه؟ (۱۲۰ دقیقه)
4. آخرین مهلت لغو بیمار؟ (۱۲ ساعت قبل)
5. افق نمایش تقویم؟ (۶۰ روز)
6. آیا پیام ثبت درخواست علاوه بر پیام تأیید ارسال شود؟ (برای pending بله و شامل کد پیگیری؛ در auto-confirm فقط پیام تأیید)
7. آیا علت رد/لغو ادمین برای بیمار نمایش/پیامک شود؟ (فقط متن عمومی؛ علت داخلی در admin)
8. نگهداری قانونی اطلاعات نوبت و SMS چند ماه/سال است؟ (نیازمند تصمیم مسئول درمانگاه)
9. نقش‌های ادمین و افراد مجاز به دیدن موبایل/کد ملی/export چه کسانی‌اند؟
10. قیمت‌ها در منبع فعلی ریال‌اند یا تومان؟ (ذخیره ریال و نمایش واحد صریح)
11. مقصد نهایی و دامنه‌های مجاز ویزیت آنلاین چیست؟ (`medogram.ir` تا زمان اعلام مقصد دیگر)
12. فاصله یادآوری؟ (۲۴ ساعت؛ برای نوبت نزدیک‌تر از آن reminder جدا ارسال نشود)

## ۳۰. معیارهای پذیرش نهایی

نسخه اول فقط وقتی آماده انتشار است که:

* مدیر بدون تغییر کد پزشک، برنامه، تعطیلی، ظرفیت و Slot آینده را مدیریت و preview کند.
* بیمار فقط Slot واقعی و قابل رزرو را ببیند و مسیر بدون JavaScript نیز کار کند.
* دو رزرو هم‌زمان از ظرفیت عبور نکنند و تست آن روی MySQL انجام شده باشد.
* هیچ تغییر status یا جابه‌جایی خارج service layer انجام نشود و AuditEvent کامل باشد.
* لغو/رد/تکمیل ظرفیت را فوراً آزاد و جابه‌جایی با قفل مرتب انجام شود.
* Patient اشتباه link یا ناخواسته ایجاد نشود و پیامک ثبت‌نام اضافی ارسال نشود.
* کد پیگیری خام در دیتابیس، URL، analytics یا log وجود نداشته باشد.
* status lookup rate-limited و لغو نیازمند POST، CSRF و session authorization باشد.
* پیامک outbox پایدار، timeout، retry، dedup، lease و dead-letter داشته و شکستش عملیات نوبت را rollback نکند.
* تاریخ/ساعت SMS، admin، UI و PDF در تهران و نمایش شمسی درست باشد.
* permission و masking در UI، query، action و export اعمال شود.
* availability بدون N+1 و در query budget تعریف‌شده باشد؛ اهداف p95 در staging اندازه‌گیری شوند.
* analytics از نام، موبایل، کد ملی، کد پیگیری و note خالی باشد.
* CTA آنلاین قیمت واقعی، هشدار اورژانس و مقصد allowlistشده داشته باشد.
* migration، cron، recovery، تنظیمات `.env.example` و runbook در README مستند و smoke test staging ثبت شده باشد.

## ۳۱. ریسک‌ها و کنترل آن‌ها

| ریسک | اثر | کنترل |
|---|---|---|
| اتکا به SQLite برای قفل | overbooking | MySQL/InnoDB در staging/production و تست concurrency مستقل |
| توقف daemon thread | گم‌شدن SMS | outbox پایدار، lease و cron worker |
| تغییر برنامه دارای نوبت | تاریخچه غلط یا نوبت بی‌Slot | عدم بازنویسی Slot رزروشده، conflict report و retire |
| ایجاد Patient در رزرو | دو پیامک و تغییر رفتار ثبت‌نام | عدم ایجاد خودکار در نسخه اول |
| brute force کد پیگیری | افشای داده بیمار | کد ۸۰بیتی، HMAC، پاسخ یکنواخت و rate limit پایدار |
| اکشن bulk اشتباه | تغییر تعداد زیاد نوبت | permission، preview، validation و AuditEvent |
| stale availability | تجربه نامناسب | کنترل نهایی زیر قفل و پیام تکمیل ظرفیت واضح |
| cron هم‌زمان | پیام تکراری | dedup key یکتا، claim/lease و idempotency |
| نشت PII در گزارش/analytics | ریسک حریم خصوصی | allowlist metadata، masking، retention و تست عدم نشت |
| پیچیدگی بیش از نیاز | تأخیر انتشار | فازبندی، خارج‌کردن waitlist/payment/PWA offline از نسخه اول |

## ۳۲. کامیت‌های پیشنهادی برای اجرای آینده

1. `feat: add appointment feature flag and domain settings`
2. `feat: add doctor schedules exceptions and slot generation`
3. `feat: add atomic appointment booking and audit trail`
4. `test: verify appointment capacity on mysql concurrency`
5. `feat: add appointment workflows to django admin`
6. `feat: add accessible Persian appointment booking flow`
7. `feat: add secure appointment status and cancellation`
8. `feat: add durable appointment sms outbox and reminders`
9. `feat: add appointment reports and online visit promotion`
10. `docs: document appointment deployment cron and recovery`
