"""Arabic text. The English sentence is the key."""

_TEXT = """
HR system|نظام الموارد البشرية
Dashboard|لوحة المتابعة
People|العاملين
Employees|الموظفين
Missing papers|الأوراق الناقصة
Time|الوقت
Daily attendance|الحضور اليومي
Monthly sheet|كشف الحضور الشهري
Vacations|الإجازات
Leave balances|أرصدة الإجازات
Penalties|الجزاءات
Bonuses and overtime|المكافآت والإضافي
Money|المالية
Payroll|المرتبات
Loans and advances|السلف والقروض
Reports|التقارير
Absence analysis|تحليل الغياب
Joiners and leavers|التعيينات وترك العمل
Setup|الإعدادات
Departments|الأقسام
Shifts|الورديات
Official holidays|العطلات الرسمية
Leave types|أنواع الإجازات
Fingerprint devices|أجهزة البصمة
Company rules|لائحة وإعدادات الشركة
Social insurance by year|التأمينات حسب السنة
Users|المستخدمين
Activity log|سجل العمليات
Download backup|تحميل نسخة احتياطية
Sign out|تسجيل الخروج
Sign in|تسجيل الدخول
Username|اسم المستخدم
Password|كلمة المرور
You do not have permission for this page.|ليس لديك صلاحية لهذه الصفحة.
Page not found.|الصفحة غير موجودة.
Back to the dashboard|العودة للوحة المتابعة
Your session expired. Go back, reload the page and try again.|انتهت الجلسة. ارجع وأعد تحميل الصفحة ثم حاول مرة أخرى.
Back|رجوع
Save|حفظ
Search by code or name|ابحث بالكود أو الاسم
Add|إضافة
Edit|تعديل
Delete|حذف
Delete this record?|هل تريد حذف هذا السجل؟
Nothing here yet|لا توجد بيانات
Excel upload|رفع من ملف إكسل
Nothing was saved. Fix these rows:|لم يتم حفظ أي شيء. صحح الصفوف التالية:
Download Excel template|تحميل نموذج إكسل
Import as pending (needs approval)|استيراد كطلبات معلقة (تحتاج موافقة)
Upload|رفع
Factory headcount|قوة المصنع
Present today|حاضرون اليوم
Late today|متأخرون اليوم
On vacation today|في إجازة اليوم
Not punched yet|لم يبصموا بعد
Vacations waiting approval|إجازات تنتظر الموافقة
{n} fingerprint IDs are not linked to any employee.|يوجد {n} رقم بصمة غير مربوط بأي موظف.
Review|مراجعة
Absences, last 14 days|الغيبات خلال آخر ١٤ يوم
No attendance data yet|لا توجد بيانات حضور بعد
Employees by department|الموظفين حسب القسم
Coming up (45 days)|مواعيد قادمة (٤٥ يوم)
Not punched today|لم يبصموا اليوم
Contract ends|انتهاء العقد
Probation ends|انتهاء فترة الاختبار
Document expires|انتهاء صلاحية مستند
Add employee|إضافة موظف
Edit employee|تعديل بيانات موظف
Export to Excel|تصدير إلى إكسل
Code, name, national ID or phone|الكود أو الاسم أو الرقم القومي أو الموبايل
All departments|كل الأقسام
Active|على رأس العمل
Terminated|ترك العمل
All|الكل
Search|بحث
Code|الكود
Name|الاسم
Department|القسم
Job title|الوظيفة
Hire date|تاريخ التعيين
Phone|الموبايل
Status|الحالة
Attendance|الحضور
Add vacation|إضافة إجازة
Add penalty|إضافة جزاء
Salary letter|خطاب مفردات مرتب
Experience certificate|شهادة خبرة
Warning letter|خطاب إنذار
End of service|إنهاء خدمة
Return this employee to active?|هل تريد إعادة الموظف للعمل؟
Rehire|إعادة تعيين
Last working day|آخر يوم عمل
Employee papers|مسوغات التعيين والأوراق
Missing:|الناقص:
Paper|المستند
File|الملف
Expiry date|تاريخ الانتهاء
Notes|ملاحظات
Received on paper|مستلم ورقياً
Add paper|إضافة مستند
Vacation balance|رصيد الإجازات
Entitlement|الاستحقاق
Adjustment|تسوية
Used|المستخدم
Remaining|المتبقي
Penalties, bonuses and permissions|الجزاءات والمكافآت والأذونات
Custody (company items held)|العهدة
Item|الصنف
Serial|الرقم المسلسل
Given|تاريخ التسليم
Returned|تاريخ الإرجاع
Mark returned|تسجيل الإرجاع
Employee code|كود الموظف
Fingerprint ID on device|رقم البصمة على الجهاز
Leave empty if it is the same as the employee code|اتركه فارغاً إذا كان هو نفس كود الموظف
Name (Arabic)|الاسم بالعربية
Name (English)|الاسم بالإنجليزية
National ID|الرقم القومي
14 digits. Birth date and gender are filled from it|١٤ رقم، ويُملأ منه تاريخ الميلاد والنوع
Birth date|تاريخ الميلاد
Gender|النوع
Male|ذكر
Female|أنثى
Shift|الوردية
Contract type|نوع العقد
Contract end date|تاريخ انتهاء العقد
Probation end date|تاريخ انتهاء فترة الاختبار
Basic salary|المرتب الأساسي
Fixed allowances|البدلات الثابتة
Socially insured|مؤمن عليه
Insurance number|الرقم التأميني
Insurable wage|الأجر التأميني
0 = use salary, within the legal limits|صفر = يُحسب من المرتب في حدود الحد الأدنى والأقصى
Bank|البنك
Bank account / IBAN|رقم الحساب / IBAN
Email|البريد الإلكتروني
Address|العنوان
Marital status|الحالة الاجتماعية
Single|أعزب
Married|متزوج
Divorced|مطلق
Widowed|أرمل
Military status|الموقف من التجنيد
Completed|أدى الخدمة
Exempted|إعفاء
Postponed|مؤجل
Not required|غير مطلوب
Education|المؤهل
Emergency contact|رقم للطوارئ
Previous service years|مدة خبرة سابقة (سنوات)
Counts toward the 30-day annual leave after 10 years|تُحتسب ضمن مدة العشر سنوات لاستحقاق ٣٠ يوم إجازة
Person with a disability (45 days leave)|من ذوي الإعاقة (إجازة ٤٥ يوم)
Exempt from fingerprint|معفى من البصمة
Permanent|غير محدد المدة
Fixed term|محدد المدة
Probation|تحت الاختبار
Temporary|مؤقت
Training|تدريب
National ID copy|صورة بطاقة الرقم القومي
Birth certificate|شهادة الميلاد
Education certificate|شهادة المؤهل
Military status certificate|شهادة الموقف من التجنيد
Criminal record certificate|صحيفة الحالة الجنائية (فيش وتشبيه)
Work permit card (Ka'b Amal)|كعب العمل
Medical form 111|نموذج ١١١ (الكشف الطبي)
Social insurance print|برنت التأمينات
Personal photos|صور شخصية
Employment contract|عقد العمل
Insurance form 1|استمارة ١ تأمينات
Insurance form 6|استمارة ٦ تأمينات
Driving licence|رخصة القيادة
Skill measurement certificate|شهادة قياس مستوى المهارة
Resignation letter|الاستقالة
Warning / investigation|إنذار / تحقيق
Other|أخرى
National ID must be 14 valid digits|الرقم القومي يجب أن يكون ١٤ رقماً صحيحاً
Employee code {code} is already used|الكود {code} مستخدم بالفعل
Fingerprint ID {pin} belongs to another employee|رقم البصمة {pin} مسجل لموظف آخر
National ID already registered for code {code}|الرقم القومي مسجل بالفعل للكود {code}
Saved|تم الحفظ
Deleted|تم الحذف
File type not allowed. Use PDF, an image or Office file.|نوع الملف غير مسموح. استخدم PDF أو صورة أو ملف أوفيس.
Employee is active again|تمت إعادة الموظف للعمل
Reason|السبب
Resignation|استقالة
End of contract|انتهاء مدة العقد
Contract end|نهاية العقد
Dismissal|فصل
Retirement|بلوغ سن المعاش
Death|وفاة
Reminder: {n} custody item(s) not returned yet|تذكير: لم يتم إرجاع {n} من أصناف العهدة
Row|صف
Added {a}, updated {u}|تمت إضافة {a} وتحديث {u}
Import employees|استيراد الموظفين
Existing codes are updated; new codes are added. If any row has an error, nothing is saved.|الأكواد الموجودة يتم تحديثها والجديدة تتم إضافتها. في حالة وجود خطأ في أي صف لا يتم حفظ شيء.
Present|حاضر
Absent|غائب
Leave|إجازة
Holiday|عطلة رسمية
Rest day|راحة أسبوعية
No data|لا توجد بيانات
Orange = late|البرتقالي = تأخير
Not yet|لم يحن بعد
In|حضور
Out|انصراف
Late (min)|تأخير (دقيقة)
Early (min)|انصراف مبكر (دقيقة)
Overtime (h)|إضافي (ساعة)
Overtime (min)|إضافي (دقيقة)
Approved {n} overtime records. Review them under Bonuses and overtime.|تم اعتماد {n} سجل إضافي. راجعها من شاشة المكافآت والإضافي.
Employee|الموظف
Date|التاريخ
Time in|وقت الحضور
Time out|وقت الانصراف
Enter a time in or a time out|أدخل وقت الحضور أو الانصراف
Invalid time|وقت غير صحيح
Manual attendance|تسجيل حضور يدوي
Imported {new} new punches out of {total}|تم استيراد {new} بصمة جديدة من {total}
Import attendance|استيراد الحضور
Upload the attlog.dat file exported from the device by USB, or an Excel sheet.|ارفع ملف attlog.dat المسحوب من الجهاز بالفلاشة، أو ملف إكسل.
Read fingerprint devices now|سحب البصمات الآن
Import from file|استيراد من ملف
Fingerprint IDs|أرقام البصمة
Show|عرض
Late|متأخر
One punch only|بصمة واحدة فقط
Fix|تصحيح
Approve all overtime measured by the device for this month?|هل تريد اعتماد كل الإضافي المسجل بالبصمة لهذا الشهر؟
Approve device overtime|اعتماد إضافي البصمة
Employee file|ملف الموظف
Late and early minutes|دقائق التأخير والانصراف المبكر
All punches|كل البصمات
Saturday|السبت
Sunday|الأحد
Monday|الاثنين
Tuesday|الثلاثاء
Wednesday|الأربعاء
Thursday|الخميس
Friday|الجمعة
Device name|اسم الجهاز
Connection|طريقة الاتصال
This server reads the device (LAN)|السيرفر يقرأ من الجهاز (شبكة داخلية)
Device sends to this server (ADMS / cloud)|الجهاز يرسل إلى السيرفر (ADMS)
Device IP address|عنوان IP للجهاز
LAN mode only, e.g. 192.168.1.201|للشبكة الداخلية فقط، مثال 192.168.1.201
Port|المنفذ
Comm key|مفتاح الاتصال (Comm Key)
Use UDP (old devices)|استخدام UDP (للأجهزة القديمة)
Serial number|الرقم المسلسل للجهاز
Required for ADMS mode|مطلوب في وضع ADMS
Enabled|مفعل
Last sync|آخر سحب
Last error|آخر خطأ
No LAN device is enabled. Add one under Fingerprint devices.|لا يوجد جهاز مفعل على الشبكة. أضف جهازاً من شاشة أجهزة البصمة.
new / total punches|بصمات جديدة / الإجمالي
connection failed|فشل الاتصال
Not linked to any employee|غير مربوط بأي موظف
Fingerprint ID|رقم البصمة
Name on device|الاسم على الجهاز
Leave type|نوع الإجازة
From|من
To|إلى
Approved|معتمدة
Pending|معلقة
Rejected|مرفوضة
Draft|مسودة
End date is before start date|تاريخ النهاية قبل تاريخ البداية
Leave is longer than a year; check the dates|الإجازة أطول من سنة، راجع التواريخ
Leave starts before the hire date|الإجازة تبدأ قبل تاريخ التعيين
{code} already has a leave in these dates|الموظف {code} لديه إجازة في نفس التواريخ
These dates are all rest days or holidays|كل هذه الأيام راحات أو عطلات رسمية
{code}: exceeds the annual balance ({left} days left)|{code}: تجاوز الرصيد السنوي (المتبقي {left} يوم)
{code}: casual leave limit for the year exceeded|{code}: تجاوز الحد السنوي للإجازة العارضة
{code}: casual leave is limited to 2 consecutive days|{code}: الإجازة العارضة بحد أقصى يومين متتاليين
Payroll {month} is already approved; this change does not alter it.|مرتبات شهر {month} معتمدة بالفعل، وهذا التعديل لن يغيرها.
Another approved vacation covers these dates|توجد إجازة معتمدة أخرى في نفس التواريخ
Unknown employee code|كود موظف غير موجود
Unknown leave type|نوع إجازة غير معروف
Both dates are required|تاريخ البداية والنهاية مطلوبان
Imported {n} records|تم استيراد {n} سجل
Import vacations|استيراد الإجازات
If any row has an error, nothing is saved. Fix the file and upload it again.|في حالة وجود خطأ في أي صف لا يتم حفظ شيء. صحح الملف وارفعه مرة أخرى.
Of which casual|منها عارضة
Carry over / adjust|ترحيل / تسوية رصيد
Year|السنة
Days (+ adds, − removes)|عدد الأيام (+ إضافة، − خصم)
Days|أيام
Balance adjustments|تسويات الأرصدة
Short code|كود مختصر
Paid %|نسبة الأجر %
Taken from annual balance|تخصم من الرصيد السنوي
Counts rest days and holidays|تشمل أيام الراحة والعطلات
Approve|اعتماد
Reject|رفض
Penalty: days of salary|جزاء: أيام خصم
Penalty: amount|جزاء: مبلغ
Written warning|إنذار كتابي
Bonus: amount|مكافأة: مبلغ
Bonus: days|مكافأة: أيام
Other deduction: amount|خصم آخر: مبلغ
Overtime hours (day)|ساعات إضافي نهاري
Overtime hours (night)|ساعات إضافي ليلي
Work on rest day (hours)|عمل يوم الراحة (ساعات)
Work on holiday (hours)|عمل يوم عطلة رسمية (ساعات)
Permission (hours excused)|إذن (بالساعات)
Type|النوع
Value|القيمة
Days, amount or hours, according to the type|أيام أو مبلغ أو ساعات حسب النوع
The value must be more than zero|القيمة يجب أن تكون أكبر من صفر
The value is too large|القيمة كبيرة جداً
A penalty needs a reason|يجب كتابة سبب الجزاء
{code}: this record is already entered|{code}: هذا السجل مُدخل من قبل
{code}: penalties pass {cap} days this month. Payroll deducts {cap} days at most.|{code}: الجزاءات تجاوزت {cap} أيام هذا الشهر، والمرتبات لا تخصم أكثر من {cap} أيام.
Before a penalty: tell the employee in writing, hear them and keep the investigation record.|قبل توقيع الجزاء: أبلغ العامل كتابةً بالمخالفة واسمع أقواله واحتفظ بمحضر التحقيق.
Cancelled|تم الإلغاء
Unknown type (see the Types sheet in the template)|نوع غير معروف (راجع ورقة الأنواع في النموذج)
Date is required|التاريخ مطلوب
Source|المصدر
Manual|يدوي
Excel|إكسل
Device|جهاز البصمة
Cancel this record?|هل تريد إلغاء هذا السجل؟
Cancel record|إلغاء
Penalty|جزاء
Bonus|مكافآت
Deduction|خصم
Overtime|إضافي
Permission|إذن
Amount|مبلغ
Warning|إنذار
Hours|ساعات
Hours day|ساعات نهاري
Hours night|ساعات ليلي
Hours rest|ساعات يوم راحة
Hours holiday|ساعات عطلة
Loan amount|قيمة السلفة
Monthly installment|القسط الشهري
First deduction month|شهر بداية الخصم
Stopped|موقوف
Paid|المسدد
Month|الشهر
Calculate payroll|حساب المرتبات
Net to pay|صافي المطلوب صرفه
Total company cost|إجمالي تكلفة الشركة
Recalculate|إعادة الحساب
Approve and lock this payroll?|هل تريد اعتماد وقفل مرتبات هذا الشهر؟
Approve and lock|اعتماد وقفل
Reopen this approved payroll?|هل تريد إعادة فتح المرتبات المعتمدة؟
Reopen|إعادة فتح
Print payslips|طباعة مفردات المرتب
Period|الفترة
{n} vacation requests in this period are still pending.|يوجد {n} طلب إجازة معلق في هذه الفترة.
Check|للمراجعة
Total|الإجمالي
Payslip|مفردات مرتب
Print|طباعة
This payroll is still a draft.|هذه المرتبات ما زالت مسودة.
Earnings|الاستحقاقات
Deductions|الاستقطاعات
Employee signature|توقيع الموظف
HR|الموارد البشرية
Basic|الأساسي
Allowances|البدلات
Absence|غياب
Unpaid leave|إجازة بدون أجر
Late / early|تأخير / انصراف مبكر
Gross|الإجمالي المستحق
Insurance|التأمينات
Income tax|ضريبة كسب العمل
Martyrs fund|صندوق الشهداء
Health insurance|التأمين الصحي الشامل
Other deductions|خصومات أخرى
Loans|السلف
Net salary|صافي المرتب
Company insurance share|حصة الشركة في التأمينات
Bank transfer|تحويل بنكي
Social insurance|التأمينات الاجتماعية
This month is approved. Reopen it before recalculating.|هذا الشهر معتمد. أعد فتحه قبل إعادة الحساب.
This period has not ended yet; recalculate after it ends.|الفترة لم تنتهِ بعد، أعد الحساب بعد انتهائها.
Penalties capped at the monthly limit|تم تحديد الجزاءات بالحد الأقصى الشهري
Loan installment only partly deducted|تم خصم جزء فقط من قسط السلفة
Net salary is negative|صافي المرتب بالسالب
Some days have no attendance data (not counted as absence)|أيام بدون بيانات بصمة (لم تُحسب غياباً)
Has days with one punch only|يوجد أيام ببصمة واحدة
Basic salary is zero|المرتب الأساسي صفر
Letter|خطاب
Switch language above to print the other version.|غيّر اللغة من أعلى لطباعة النسخة الأخرى.
Export to Excel with charts|تصدير إلى إكسل مع الرسوم البيانية
Total absences|إجمالي الغيبات
Absences|الغيبات
Absence rate of headcount %|نسبة الغياب من قوة المصنع %
Average absences per day|متوسط الغيبات في اليوم
Absences without permission|غيبات بدون إذن
Without permission, share of total absences %|نسبة الغياب بدون إذن من إجمالي الغياب %
Without permission|بدون إذن
Absences include vacations (not business missions) and absence without permission.|الغيبات تشمل الإجازات (ما عدا المأموريات) والغياب بدون إذن.
Daily absences|الغيبات اليومية
Absences by department|الغيبات حسب القسم
Most absent|الأكثر غياباً
Most often late|الأكثر تأخيراً
Times late|عدد مرات التأخير
Late 3+ times and absent without permission|تأخر ٣ مرات فأكثر وغاب بدون إذن
Summary|ملخص
Measure|البيان
Daily|يومي
Working days|أيام العمل
Count|العدد
Joined|المعينون
Left|تاركو العمل
Headcount at month end|القوة آخر الشهر
Turnover %|معدل دوران العمالة %
Set up your HR system|إعداد نظام الموارد البشرية
Company name (English)|اسم الشركة بالإنجليزية
Company name (Arabic)|اسم الشركة بالعربية
At least 8 characters|٨ حروف على الأقل
Create account|إنشاء الحساب
Enter a username and a password of at least 8 characters|أدخل اسم مستخدم وكلمة مرور من ٨ حروف على الأقل
Account created. Sign in.|تم إنشاء الحساب. سجل الدخول.
Too many attempts. Wait five minutes.|محاولات كثيرة. انتظر خمس دقائق.
Wrong username or password|اسم المستخدم أو كلمة المرور غير صحيحة
Current password|كلمة المرور الحالية
New password|كلمة المرور الجديدة
Wrong current password|كلمة المرور الحالية غير صحيحة
Password must be at least 8 characters|كلمة المرور يجب ألا تقل عن ٨ حروف
Change password|تغيير كلمة المرور
Attendance and leave|الحضور والإجازات
System administrator|مدير النظام
Finance / payroll|الحسابات / المرتبات
Starts|يبدأ
Ends|ينتهي
Earlier than the start means a night shift|إذا كان قبل وقت البداية فهي وردية ليلية
Grace period (minutes)|فترة السماح (دقيقة)
Weekly rest days|أيام الراحة الأسبوعية
Minimum insurable wage|الحد الأدنى لأجر الاشتراك
Maximum insurable wage|الحد الأقصى لأجر الاشتراك
Employee share %|حصة العامل %
Company share %|حصة الشركة %
No|لا
Yes|نعم
Payroll month starts on day|يبدأ شهر المرتبات يوم
1 = calendar month. 21 = from the 21st of last month to the 20th|١ = الشهر الميلادي. ٢١ = من ٢١ الشهر السابق إلى ٢٠ الحالي
Count attendance from|بداية احتساب الحضور
Days before this are never counted as absence|الأيام قبل هذا التاريخ لا تُحسب غياباً أبداً
Read fingerprint devices every (minutes)|سحب البصمات كل (دقيقة)
Days per month for daily rate|عدد أيام الشهر لحساب أجر اليوم
Working hours per day|ساعات العمل في اليوم
Absence, lateness and overtime are priced on|أساس حساب الغياب والتأخير والإضافي
Basic + allowances|الأساسي + البدلات
Days deducted for one absence day|أيام الخصم عن يوم الغياب
Lateness deduction|خصم التأخير
Actual late minutes|بالدقائق الفعلية
Fixed steps (below)|شرائح ثابتة (أدناه)
No deduction|بدون خصم
Lateness steps (minutes:days)|شرائح التأخير (دقائق:أيام)
Example: 15:0.25, 30:0.5, 60:1|مثال: 15:0.25, 30:0.5, 60:1
Maximum penalty days per month|أقصى أيام جزاء في الشهر
Labour Law: 5 days|قانون العمل: ٥ أيام
Pay overtime automatically from fingerprint|صرف الإضافي تلقائياً من البصمة
Ignore overtime shorter than (minutes)|تجاهل الإضافي الأقل من (دقيقة)
Day overtime rate (× hour)|معامل الإضافي النهاري (× الساعة)
Night overtime rate (× hour)|معامل الإضافي الليلي (× الساعة)
Rest day work rate (× hour)|معامل العمل يوم الراحة (× الساعة)
Holiday work rate (× hour)|معامل العمل في العطلة (× الساعة)
Night starts|بداية الليل
Night ends|نهاية الليل
Casual leave days per year|أيام العارضة في السنة
Casual leave days in a row|أيام العارضة المتتالية
Annual personal tax exemption|الإعفاء الشخصي السنوي
Tax brackets [upper limit, %]|شرائح الضريبة [الحد الأعلى، %]
Change only when the tax law changes|غيّرها فقط عند تعديل قانون الضرائب
Income levels that remove lower brackets|حدود الدخل التي تُلغي الشرائح الأدنى
Martyrs fund % of salary|صندوق الشهداء % من الأجر
Universal health insurance, employee %|التأمين الصحي الشامل، حصة العامل %
Keep 0 unless it applies in your governorate|اتركه صفر ما لم يكن مطبقاً في محافظتك
Required employee papers|الأوراق المطلوبة من الموظف
The tax tables are not valid|جدول الضريبة غير صحيح
Lateness steps must look like 15:0.25, 30:0.5|شرائح التأخير يجب أن تكون مثل 15:0.25, 30:0.5
Payroll start day must be between 1 and 28|يوم بداية المرتبات من ١ إلى ٢٨
Days per month and hours per day must be more than zero|أيام الشهر وساعات اليوم يجب أن تكون أكبر من صفر
Enter when the night starts and ends|أدخل بداية ونهاية الليل
Role|الصلاحية
Leave empty to keep the current one|اتركها فارغة للإبقاء على الحالية
You cannot remove your own administrator access|لا يمكنك إلغاء صلاحية المدير من حسابك
This record already exists|هذا السجل موجود بالفعل
User|المستخدم
Action|العملية
Details|التفاصيل
{field} is required|الحقل «{field}» مطلوب
{field} cannot be negative|الحقل «{field}» لا يمكن أن يكون بالسالب
Invalid choice for {field}|قيمة غير صحيحة في «{field}»
Cannot delete: it is used by other records|لا يمكن الحذف لأنه مستخدم في سجلات أخرى
"""

AR = dict(line.split("|", 1) for line in _TEXT.strip().splitlines())
