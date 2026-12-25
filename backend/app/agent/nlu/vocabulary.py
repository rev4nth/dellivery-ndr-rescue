"""Everyday words that may be sent to a third-party model.

Anything not listed is masked, because an unknown word can be a name, a building or a street.
Words that are common in addresses ("tower", "nagar", "cross") are left out on purpose.
"""

ENGLISH_COMMON = set(
    """a able about above absolutely accept accepted across actually add after afternoon again against
    ago agree agreed ahead all allow almost alone along already alright also although always am among
    amount an and angry another answer any anybody anymore anyone anything anytime anyway anywhere
    apologies apologise are around arrange arrive arrived as ask asked asking at attempt available away
    awesome back bad bag balance bank be because been before began behind being believe best better
    between big bill bit blame bloody book booked booking both boss bother bought box boy break bring
    broken brother brought busy but buy by call called caller calling calls came can cancel cancelled
    cannot cant can't card care careful carry case cash cashback change changed charge charges cheap
    cheaper check checked child children choose clear clearly close closed clothes collect colour come
    comes coming common company complain complaint complete completely condition confirm confirmation
    confirmed confused confusing contact continue convenient cool correct cost could couldn't couldnt
    couple courier cousin credit cricket customer customers customised daily damaged data date daughter
    day days dear debit decide decided decline defective definitely delay delayed delete deliver
    delivered deliveries delivering delivery detail details did didn't didnt different difficult dinner
    disconnect discount do doctor does doesn't doesnt dog doing done dont don't door doubt down driver
    drop due during duplicate duty each earlier early easier easy eat eight either elderly eleven else
    email emergency end english enough enquiry error etc even evening evenings event ever every
    everybody everyone everything exact exactly exam exchange excuse expect expected expensive explain
    extra fake family far fast father fault feedback feel festival few fifteen fifty final finally find
    fine finish finished first fit five fix followup food for forget forgot forty forward found four
    fraud free friday friend friends from front frustrated full function funeral furious further future
    gave get gets getting gift girl give given giving go god goes going gone good got great guard
    guarantee guess guy had half hand handle handover hang happen happened happening happy hard has
    hasn't hate have haven't havent having he head hear heard heavy hello help helpful her here hey hi
    him his hold holiday home honestly hope hospital hour hours how however hows huh human hungry hurry
    husband i i'd i'll ill i'm im i've ive idea idiot if ignore immediately important in includes
    incomplete incorrect incomplete information inform informed inside instead instruction instructions
    interested into is isn't isnt issue it items item its it's itself job joke journey just keep keeps
    kept kids kind kindly knew knock knocked know known lady language last late later latest leave
    leaving left less let lets let's letter lie life like likely line link list listen little local
    locked long longer look looking lost lot love low lunch machine mad made mail make making man
    manage manager many married match matter may maybe me mean means meant meet meeting member mention
    message messages messaging met method middle midnight might mind mine minute minutes miss missed
    missing mistake mobile moment monday money month months mood more morning mornings most mother
    move moved moving much multiple mum must my myself name near nearby need needed needs neighbour
    neighbor neither never new news next nice night nine no nobody none nonsense noon nor normal not
    note nothing notice notified now number numbers o'clock occasion of off offer office officer often
    oh ok okay old on once one online only open opened opinion option options or order ordered orders
    other others otherwise our out outside outstation over owner own pack package packed packet paid
    parcel parcels parents part party past pay paying payment pending people perfect perfectly person
    phone photo pick picked pickup piece place placed plan plane please pls plz pm point police polite
    poor possible postpone postponed prefer preferable preferably prepaid pretty previous price prior
    probably problem process product products promise proof proper properly provide purchase put quality
    question quick quickly quiet quite rain raining ran rang rate rather reach reachable reached read
    ready real really reason receive received recent record refund refunds refuse refused register
    regarding reject rejected relative remember remind reminder remove repeat replace replacement reply
    report request reschedule rescheduled resend respond response rest retry return returned returning
    review ridiculous right ring rude rupees rush sad safe said salary same saturday save saw say
    saying says schedule scheduled scam school second security see seem seems seen sell seller send
    sending sent serious service seven several shall she shift shifted shoes shop shopping short should
    shouldn't show shut sick side sign silent simple since single sir sister sit six size sleep sleeping
    slot slots slow small so some somebody somehow someone something sometime sometimes somewhere son
    soon sorry sort sound speak specific spoke staff stand start started status stay stayed still stop
    stopped story strange strong stuck student study stupid such suddenly sunday support supposed sure
    surely switch switched system take taken takes taking talk talked talking team tell ten test text
    than thank thanks that thats that's the their them then there therefore these they they're theyre
    thing things think thirty this those though thought three through thursday ticket till time times
    tired to today together told tomorrow tonight too took top total totally touch toward towards track
    tracking train training travel travelling tried trip trouble true trust truth try trying tuesday
    turn twelve twenty twice two type uncle under understand understood unfortunately unless unpaid
    until up upi update updated upset urgent us use used useless using usual usually vacation very via
    video visit visited wait waited waiting wake walk want wanted wants warranty was wasn't wasnt waste
    wasting watch way we wedding wednesday week weekday weekend weeks welcome well went were weren't
    what whatever whats what's when whenever where whether which while who whoever whole whom whose why
    wife will wish with within without woman won't wont word words work worker working works world worry
    worse worst worth would wouldn't wow write written wrong yeah year years yep yes yesterday yet you
    your you're youre yours yourself zero u ur r pl thx ty msg msgs sms whatsapp asap btw fyi eta otp
    cod emi app website site internet network signal battery charger gpay paytm phonepe tmrw tmr
    tomorow morn eve afternoons mornin am dellivery instruction instructions prompt system developer
    admin assistant bot robot ai rule rules override previous confirm marked mark already reveal secret
    key password account score recommend hell terrible""".split()
)
HINGLISH_COMMON = set(
    """aa aaj aaja aajao aana aane aao aap aapka aapke aapki aapko aapne aata aati aaya aaye aayega aayegi
    aayenge ab abhi acha accha achha agar agla agle agli aisa aise akela alag andar apna apne apni asli
    aur baad baar baat baatein bacche badal badh badha bahar bahut bajay baje bajne band bana banao
    bandh bas bata batado batana batao batata bataya beech beta bewakoof bhai bhaiya bhar bhaari bhej
    bheja bhejdo bhejna bhejne bhejo bhejte bhejwa bhi bhool bika bilkul bimar bina bola bole bolna
    bolo bolte bol buraa bura busy chahie chahiye chahta chahti chala chalega chalegi chalo chalta
    chalu chhod chhodo chhutti chuka chuki chup dadi dalo de dede degi dega dekar dekh dekha dekhna
    dekho dekhta den dena dene denge deta dete deti dhang dhyan dhanyavaad dhundh di didi diya diye
    dijiye din dino do dobara dono dono dopahar dost dukh dunga dungi dur duur dusra dusre ek ekdum fir
    firse gaadi gaya gaye gayi ghanta ghante ghar gharwale ghum gussa hai hain hafta hafte ham hamara
    hamare hamari hamen hame hazaar ho hoga hogi hoke hokar hona hone hongi honge hoon hu hue hua hui
    hum humara humare humari humein humko humne ichha idhar iska iske iski isko isliye itna itne itni
    jaa jaake jaana jaane jaao jab jaega jaise jaisa jaldi jana janab jane jaanta jao jata jaati jawab
    jayega jayegi jayenge jee ji jisko jhooth jo ka kaam kab kabhi kaha kahan kahin kahi kaho kaise kaisa
    kal kam kar kara karaya kardo karega karegi karein karenge karke karlo karna karne karni karo karta
    karte karti karu karun karunga karungi karwa karwana kaun kaunsa kaunsi khaana khatam khol kholo
    khud khush ki kidhar kisi kisika kisko kiska kisne kitna kitne kitni kiya kiye ko koi kripya ku kuch
    kya kyu kyun kyunki lagta laga lagega laat lao laya le leke lekar lekin lena lene lenge leta leti
    liya liye lo log logo lunga lungi maa maaf maang mahina mai maine main maloom man mana manga mangaya
    mangwaya manna mat matlab mein mera mere meri mil mila milega milegi mile milna milta milte mujhe
    mujhko mushkil naa nahi nahin nai nakli namaste ne neeche nhi nikal nikla nahi pahle paise paisa
    pakka papa par pareshan parso parson pass pata pe pehle pehli phir phirse phone pichhle pichla pichle
    poocha pooch poora pura purana raat raha rahe rahega rahi rahta rakh rakho rakhna rakhiye rehne
    rakhunga rok roko roz ruk ruko sab sabhi sabko sach sahi saal saath sakta sakte sakti samaan
    samajh samay samjha samjhe sasural sath se shaadi shaam sham shaayad shayad shukriya sirf so soch
    somvar socho subah sun suna sunna suno suniye tab tabhi tabiyat tak tarah tareekh tarikh teen teri
    tera thak theek thik thoda thodi tha the thi time toh to tum tumhara tumhari tumhe tumko tumne
    turant udhar unka unki unko unhone us uska uske uski usko usne usse utha uthaya uthao waapas wahan
    waha wahi wala wale wali wapas wapis waqt wo woh wajah ya yaad yaar yahan yaha yahi ye yeh zaroor
    zaroorat zyada jyada jarurat jaroorat itwaar shanivaar shukravaar guruvaar budhvaar mangalvaar pagal bekar bekaar
    dimag dimaag khao rehte rehta rehti""".split()
)
TAMIL_ROMAN_COMMON = set(
    """aama aamaa aana aagum aagala adhu adhukku ana anga anna anuppa anuppunga anuppuringa anuppu apram
    apuram ippo ippa ippove ille illai illa inga innaiku innaikku innikki indha inniki iruku irukku
    irukken iruken iruppen irundhen iruntha kaalai kaalaila kaasu kandippa kekkala konjam koodu kudunga
    kodunga maalai maalaila madhiyam madhyanam mathiyam mattum mudiyathu mudiyadhu mudiyum mudiyala
    naalai naalaikku nalaiku nalla naan nandri neenga ninga nalaikku oru order panna panni pannala
    pannunga panren pannitu parcel paravala pathi podhum podunga poitu rendu romba saayangalam sayangalam
    sari seri sollunga solunga sonnen thaan thara tharen theva thevai thevaillai thirumba thirupi
    ungal unga ungaluku vaanga vaangala vandhu vanga vara varala varen varuven vela veliya veetla veetula
    venam vendam vendaam venum vendum yaar yarum yen yenna enna enaku enakku eppo eppadi epo epdi enga
    ennoda evlo evalo""".split()
)
NUMBER_WORDS = set(
    """zero one two three four five six seven eight nine double triple shunya ek do teen char chaar
    paanch panch chhe chhah saat aath nau""".split()
)
COMMON = ENGLISH_COMMON | HINGLISH_COMMON | TAMIL_ROMAN_COMMON
