'use client'
// Hinglish (Roman script) is the default; Hindi (Devanagari) and English are options.
// Copy follows brand/voice: always "aap", respectful imperatives, no AI talk,
// Brand spelling is "Vyasa Ji" (design system v2.2); he calls himself "Vyasa".
import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { Language } from './types'

const dict = {
  wordmark: { hinglish: 'Vyasa Ji', hindi: 'व्यास जी', en: 'Vyasa Ji' },
  splashLine: { hinglish: 'Yeh subah aapke liye rakhi hai', hindi: 'यह सुबह आपके लिए रखी है', en: 'This morning was kept for you' },
  // Onboarding opens with Vyasa introducing himself and what he does (Varun, 30 Nov), then asks.
  onboardIntro: {
    hinglish: [
      'Namaste. Main Vyasa hoon.',
      'Roz subah main aapko phone karunga. Kuch minute ki baat: thodi saans, ek achhi baat, aur aapke din ki baat.',
      'Din mein kuch yaad rakhna ho, to main WhatsApp par yaad dila dunga. Aur aap mere zariye apno ko aashirvaad bhi bhej sakte hain.',
      'Pehle, aapse teen chhoti baatein jaan loon.',
    ],
    hindi: [
      'नमस्ते। मैं व्यास हूँ।',
      'रोज़ सुबह मैं आपको फ़ोन करूँगा। कुछ मिनट की बात: थोड़ी साँस, एक अच्छी बात, और आपके दिन की बात।',
      'दिन में कुछ याद रखना हो, तो मैं WhatsApp पर याद दिला दूँगा। और आप मेरे ज़रिए अपनों को आशीर्वाद भी भेज सकते हैं।',
      'पहले, आपसे तीन छोटी बातें जान लूँ।',
    ],
    en: [
      'Namaste. I am Vyasa.',
      'Every morning I will call you. A few minutes: a few breaths, one good thought, and your day.',
      'If you need to remember something, I will remind you on WhatsApp. And you can send blessings to your loved ones through me.',
      'First, let me learn three small things about you.',
    ],
  },
  // When they already heard the intro screen, onboarding opens with only this.
  onboardIntroShort: { hinglish: 'Chaliye, teen chhoti baatein.', hindi: 'चलिए, तीन छोटी बातें।', en: 'Let us begin: three small things.' },
  typeInstead: { hinglish: 'Likhkar bataiye', hindi: 'लिखकर बताइए', en: 'Type instead' },
  orSpeak: { hinglish: 'Ya boliye', hindi: 'या बोलिए', en: 'Or speak' },
  micOn: { hinglish: 'Mic chalu hai', hindi: 'माइक चालू है', en: 'Mic is on' },
  micOffWarn: { hinglish: 'Mic band hai. Vyasa Ji aapko sun nahi sakte.', hindi: 'माइक बंद है। व्यास जी आपको सुन नहीं सकते।', en: 'Mic is off. Vyasa Ji cannot hear you.' },
  muteMic: { hinglish: 'Mic band kijiye', hindi: 'माइक बंद कीजिए', en: 'Mute mic' },
  unmuteMic: { hinglish: 'Mic chalu kijiye', hindi: 'माइक चालू कीजिए', en: 'Unmute mic' },
  tapAnywhere: { hinglish: 'Kahin bhi chhuiye', hindi: 'कहीं भी छुइए', en: 'Tap anywhere' },
  skip: { hinglish: 'Chhod dijiye', hindi: 'छोड़ दीजिए', en: 'Skip' },
  back: { hinglish: 'Wapas', hindi: 'वापस', en: 'Back' },
  next: { hinglish: 'Aage', hindi: 'आगे', en: 'Next' },
  listenMore: { hinglish: 'Aage suniye', hindi: 'आगे सुनिए', en: 'Keep listening' },
  yesSure: { hinglish: 'Ji, zaroor', hindi: 'जी, ज़रूर', en: 'Yes, of course' },
  hearAgain: { hinglish: 'Phir se suniye', hindi: 'फिर से सुनिए', en: 'Hear it again' },
  youSpeaking: { hinglish: 'Aap boliye… Vyasa Ji sun rahe hain', hindi: 'आप बोलिए… व्यास जी सुन रहे हैं', en: 'Go on… Vyasa Ji is listening' },
  yourTurn: { hinglish: 'Boliye, Vyasa Ji sun rahe hain', hindi: 'बोलिए, व्यास जी सुन रहे हैं', en: 'Speak, Vyasa Ji is listening' },
  tapToListen: { hinglish: 'Suniye: Vyasa Ji ki awaaz', hindi: 'सुनिए: व्यास जी की आवाज़', en: 'Listen to Vyasa Ji' },
  openInBrowser: {
    hinglish: 'WhatsApp ke andar awaaz aur mic theek se nahi chalte. Upar ⋯ dabakar "Safari mein kholiye" chuniye.',
    hindi: 'WhatsApp के अंदर आवाज़ और माइक ठीक से नहीं चलते। ऊपर ⋯ दबाकर "Safari में खोलिए" चुनिए।',
    en: 'Sound and mic do not work well inside WhatsApp. Tap ⋯ at the top and choose "Open in Safari".',
  },
  turnOnSound: { hinglish: 'Awaaz chalu kijiye', hindi: 'आवाज़ चालू कीजिए', en: 'Turn on sound' },
  vyasSpeaking: { hinglish: 'Vyasa Ji bol rahe hain', hindi: 'व्यास जी बोल रहे हैं', en: 'Vyasa Ji is speaking' },
  waitingForYou: { hinglish: 'Aapke jawaab ka intezaar', hindi: 'आपके जवाब का इंतज़ार', en: 'Waiting for you' },

  introLines: {
    // Vyasa: an unhurried elder. He greets, then says plainly what he will do for the person.
    hinglish: [
      'Namaste. Main Vyasa hoon.',
      'Roz subah, aapke chune samay par, main aapko phone karunga. Paanch minute: thodi saans, ek achhi baat, aur aapke man ki baat.',
      'Din mein jo kaam yaad rakhna ho, main WhatsApp par yaad dila dunga.',
      'Aap jo bataenge, main yaad rakhunga. Agli subah wahin se baat aage badhegi.',
      'Aur jab man ho, aap mere zariye apno ko aashirvaad bhej sakte hain.',
      'Pehle, aapse teen chhoti baatein jaan loon?',
    ],
    hindi: [
      'नमस्ते। मैं व्यास हूँ।',
      'रोज़ सुबह, आपके चुने समय पर, मैं आपको फ़ोन करूँगा। पाँच मिनट: थोड़ी साँस, एक अच्छी बात, और आपके मन की बात।',
      'दिन में जो काम याद रखना हो, मैं WhatsApp पर याद दिला दूँगा।',
      'आप जो बताएँगे, मैं याद रखूँगा। अगली सुबह वहीं से बात आगे बढ़ेगी।',
      'और जब मन हो, आप मेरे ज़रिए अपनों को आशीर्वाद भेज सकते हैं।',
      'पहले, आपसे तीन छोटी बातें जान लूँ?',
    ],
    en: [
      'Namaste. I am Vyasa.',
      'Every morning, at a time you choose, I will call you. Five minutes: a few breaths, a good thought, and whatever is on your mind.',
      'Anything you need to remember during the day, I will remind you on WhatsApp.',
      'What you tell me, I will remember. The next morning we carry on from there.',
      'And whenever you wish, you can send blessings to your loved ones through me.',
      'First, may I learn three small things about you?',
    ],
  },

  signupTitle: { hinglish: 'Apna WhatsApp number likhiye', hindi: 'अपना WhatsApp नंबर लिखिए', en: 'Your WhatsApp number' },
  signupBody: {
    hinglish: 'Vyasa Ji isi number par aapko ek sandesh bhejenge. Na password yaad rakhna, na OTP.',
    hindi: 'व्यास जी इसी नंबर पर आपको एक संदेश भेजेंगे। न पासवर्ड याद रखना, न OTP।',
    en: 'Vyasa Ji will send you a message on this number. No password, no OTP.',
  },
  sendMeMessage: { hinglish: 'Sandesh bhejiye', hindi: 'संदेश भेजिए', en: 'Send me the message' },
  orSendNamaste: { hinglish: 'Ya khud WhatsApp par "Namaste" bhejiye', hindi: 'या ख़ुद WhatsApp पर "नमस्ते" भेजिए', en: 'Or send "Namaste" on WhatsApp yourself' },
  sentTitle: { hinglish: 'WhatsApp dekhiye', hindi: 'WhatsApp देखिए', en: 'Check WhatsApp' },
  sentBody: {
    hinglish: 'Vyasa Ji ne aapko WhatsApp par sandesh bheja hai. Usmein diye link par tap kijiye, ya "Haan" likh kar jawaab dijiye.',
    hindi: 'व्यास जी ने आपको WhatsApp पर संदेश भेजा है। उसमें दिए लिंक पर टैप कीजिए, या "हाँ" लिखकर जवाब दीजिए।',
    en: 'Vyasa Ji has sent you a WhatsApp message. Tap the link in it, or reply "Haan".',
  },
  sendAgain: { hinglish: 'Sandesh phir bhejiye', hindi: 'संदेश फिर भेजिए', en: 'Send it again' },
  changeNumber: { hinglish: 'Number badaliye', hindi: 'नंबर बदलिए', en: 'Change number' },
  phoneInvalid: { hinglish: 'Number theek se likhiye: 10 ank.', hindi: 'नंबर ठीक से लिखिए: 10 अंक।', en: 'Please enter a 10-digit number.' },
  phoneNotOnWa: { hinglish: 'Is number par WhatsApp nahi mila.', hindi: 'इस नंबर पर WhatsApp नहीं मिला।', en: 'This number is not on WhatsApp.' },
  phoneTooSoon: { hinglish: 'Sandesh bhej diya hai. Thodi der mein phir koshish kijiye.', hindi: 'संदेश भेज दिया है। थोड़ी देर में फिर कोशिश कीजिए।', en: 'Message already sent. Please try again in a little while.' },
  tryLater: { hinglish: 'Abhi jud nahi paaye. Thodi der mein phir kijiye.', hindi: 'अभी जुड़ नहीं पाए। थोड़ी देर में फिर कीजिए।', en: 'Could not connect right now. Please try again shortly.' },
  linkExpired: { hinglish: 'Yeh link purana ho gaya. Phir se number likhiye.', hindi: 'यह लिंक पुराना हो गया। फिर से नंबर लिखिए।', en: 'This link has expired. Please enter your number again.' },
  joining: { hinglish: 'Jod rahe hain…', hindi: 'जोड़ रहे हैं…', en: 'Signing you in…' },
  signupNever: {
    hinglish: 'Ek baat yaad rakhiye: Vyasa Ji kabhi OTP, PIN ya Aadhaar nahi maangenge.',
    hindi: 'एक बात याद रखिए: व्यास जी कभी OTP, PIN या आधार नहीं माँगेंगे।',
    en: 'Remember: Vyasa Ji will never ask for an OTP, PIN or Aadhaar.',
  },
  signupCta: { hinglish: 'WhatsApp se judiye', hindi: 'WhatsApp से जुड़िए', en: 'Continue with WhatsApp' },
  signupWaiting: { hinglish: 'WhatsApp par "Namaste" bhej dijiye', hindi: 'WhatsApp पर "नमस्ते" भेज दीजिए', en: 'Send "Namaste" on WhatsApp' },
  signupWaitingBody: {
    hinglish: 'Sandesh pehle se likha hai. Bhejiye aur yahan laut aaiye, hum apne aap aage badh jayenge.',
    hindi: 'संदेश पहले से लिखा है। भेजिए और यहाँ लौट आइए, हम अपने आप आगे बढ़ जाएँगे।',
    en: 'The message is already written. Send it and come back here, we will move on by ourselves.',
  },
  openWhatsAppAgain: { hinglish: 'WhatsApp phir kholiye', hindi: 'WhatsApp फिर खोलिए', en: 'Open WhatsApp again' },
  demoWithoutWa: { hinglish: 'WhatsApp ke bina dekhiye (demo)', hindi: 'WhatsApp के बिना देखिए (डेमो)', en: 'Try without WhatsApp (demo)' },
  demoSent: { hinglish: 'Bhej diya (demo)', hindi: 'भेज दिया (डेमो)', en: 'Sent (demo)' },
  joined: { hinglish: 'Jud gaye', hindi: 'जुड़ गए', en: 'Connected' },
  saveNumber: {
    hinglish: 'Vyasa Ji ka number "Vyasa Ji" naam se save kar lijiye, taaki subah ki call pehchaan sakein.',
    hindi: 'व्यास जी का नंबर "व्यास जी" नाम से सेव कर लीजिए, ताकि सुबह की कॉल पहचान सकें।',
    en: 'Save Vyasa Ji\'s number as "Vyasa Ji" so you recognise the morning call.',
  },

  progress: { hinglish: 'Pehchaan', hindi: 'पहचान', en: 'Getting to know you' },
  // Mic states, so it is always clear whether Vyasa Ji is listening.
  pressAndSpeak: { hinglish: 'Mic dabaiye aur boliye', hindi: 'माइक दबाइए और बोलिए', en: 'Tap the mic and speak' },
  micHint: { hinglish: 'Bolkar ruk jaiye, main samajh loonga', hindi: 'बोलकर रुक जाइए, मैं समझ लूँगा', en: 'Speak, then pause. I will catch it' },
  listening: { hinglish: 'Boliye, main sun raha hoon…', hindi: 'बोलिए, मैं सुन रहा हूँ…', en: 'Go on, I am listening…' },
  doneSpeaking: { hinglish: 'Ho gaya', hindi: 'हो गया', en: 'Done' },
  didntCatch: { hinglish: 'Theek se sun nahi paaya. Ek baar phir boliye.', hindi: 'ठीक से सुन नहीं पाया। एक बार फिर बोलिए।', en: 'I did not quite catch that. Please say it once more.' },
  vyasaSpeakingWait: { hinglish: 'Vyasa Ji bol rahe hain…', hindi: 'व्यास जी बोल रहे हैं…', en: 'Vyasa Ji is speaking…' },
  orType: { hinglish: 'Ya yahan likhiye', hindi: 'या यहाँ लिखिए', en: 'Or type here' },
  orChoose: { hinglish: 'Ya neeche se chuniye', hindi: 'या नीचे से चुनिए', en: 'Or choose below' },
  understood: { hinglish: 'Maine yeh samjha', hindi: 'मैंने यह समझा', en: 'What I understood' },
  // End of onboarding: the first call comes right away; the daily time is asked after it (Varun, 30 Nov).
  thanksKnow: {
    hinglish: 'Bas itna kaafi hai. Chaliye, pehli baat abhi kar lete hain. Paanch minute: thodi saans, ek achhi baat, aur aapka din.',
    hindi: 'बस इतना काफ़ी है। चलिए, पहली बात अभी कर लेते हैं। पाँच मिनट: थोड़ी साँस, एक अच्छी बात, और आपका दिन।',
    en: 'That is enough for now. Come, let us have our first talk right away. Five minutes: a few breaths, one good thought, and your day.',
  },
  timeAfterCall: { hinglish: 'Aaj ki baat achhi lagi.', hindi: 'आज की बात अच्छी लगी।', en: 'I enjoyed our talk today.' },
  timeQ: { hinglish: 'Roz subah kis samay baat karein?', hindi: 'रोज़ सुबह किस समय बात करें?', en: 'What time shall we talk each morning?' },
  timeSet: { hinglish: 'Theek hai. Kal subah {t} baje phone karunga.', hindi: 'ठीक है। कल सुबह {t} बजे फ़ोन करूँगा।', en: 'All right. I will call you tomorrow at {t}.' },
  timeSent: { hinglish: 'Aapke WhatsApp par ek sandesh bhej diya hai.', hindi: 'आपके WhatsApp पर एक संदेश भेज दिया है।', en: 'I have sent you a message on WhatsApp.' },
  timeOk: { hinglish: 'Theek hai', hindi: 'ठीक है', en: 'All right' },
  timeFailed: { hinglish: 'Abhi samay save nahi hua. Ek baar phir chuniye.', hindi: 'अभी समय सेव नहीं हुआ। एक बार फिर चुनिए।', en: 'That did not save. Please choose again.' },
  notNow: { hinglish: 'Abhi nahi', hindi: 'अभी नहीं', en: 'Not now' },
  homeTimeCard: { hinglish: 'Roz subah kis samay baat karein? Samay chuniye', hindi: 'रोज़ सुबह किस समय बात करें? समय चुनिए', en: 'What time shall we talk each morning? Choose a time' },
  talkToVyasa: { hinglish: 'Vyasa Ji se baat kijiye', hindi: 'व्यास जी से बात कीजिए', en: 'Talk to Vyasa Ji' },
  privacy: {
    hinglish: 'Aapki baatein sirf aapki rehti hain. Na bechi jaati hain, na dikhayi jaati hain. Call ki awaaz 24 ghante mein mita di jaati hai.',
    hindi: 'आपकी बातें सिर्फ़ आपकी रहती हैं। न बेची जाती हैं, न दिखाई जाती हैं। कॉल की आवाज़ 24 घंटे में मिटा दी जाती है।',
    en: 'Your words stay yours. Never sold, never shown. Call audio is deleted within 24 hours.',
  },
  firstCallNow: { hinglish: 'Pehli baat abhi kijiye', hindi: 'पहली बात अभी कीजिए', en: 'Have the first talk now' },
  startTomorrow: { hinglish: 'Kal subah se shuru kijiye', hindi: 'कल सुबह से शुरू कीजिए', en: 'Start tomorrow morning' },

  morningTalk: { hinglish: 'Subah ki baatcheet', hindi: 'सुबह की बातचीत', en: 'Morning talk' },
  calling: { hinglish: 'call kar rahe hain', hindi: 'कॉल कर रहे हैं', en: 'is calling' },
  later: { hinglish: 'Thodi der mein', hindi: 'थोड़ी देर में', en: 'A little later' },
  answer: { hinglish: 'Uthaiye', hindi: 'उठाइए', en: 'Answer' },
  snoozed: { hinglish: 'Theek hai. Das minute baad phir call karunga.', hindi: 'ठीक है। दस मिनट बाद फिर कॉल करूँगा।', en: 'All right. I will call again in ten minutes.' },
  endCall: { hinglish: 'Samaapt kijiye', hindi: 'समाप्त कीजिए', en: 'End' },
  keepTalking: { hinglish: 'Aur baat karni ho to bas boliye', hindi: 'और बात करनी हो तो बस बोलिए', en: 'Want to talk more? Just keep speaking' },
  you: { hinglish: 'Aap', hindi: 'आप', en: 'You' },
  demoCall: { hinglish: 'Demo baatcheet', hindi: 'डेमो बातचीत', en: 'Demo talk' },
  nextPart: { hinglish: 'Agla hissa', hindi: 'अगला हिस्सा', en: 'Next part' },
  connecting: { hinglish: 'Jod rahe hain…', hindi: 'जोड़ रहे हैं…', en: 'Connecting…' },

  stage_saans: { hinglish: 'Saans', hindi: 'साँस', en: 'Breath' },
  stage_vichaar: { hinglish: 'Aaj ka vichaar', hindi: 'आज का विचार', en: "Today's thought" },
  stage_baatcheet: { hinglish: 'Baatcheet', hindi: 'बातचीत', en: 'Talk' },
  stage_aaj: { hinglish: 'Aaj ka din', hindi: 'आज का दिन', en: 'Your day' },
  stage_shaam: { hinglish: 'Aaj shaam ke liye', hindi: 'आज शाम के लिए', en: 'For this evening' },
  stage_closing: { hinglish: 'Vidaai', hindi: 'विदाई', en: 'Goodbye' },

  callEnded: { hinglish: 'Aaj ki baat poori hui', hindi: 'आज की बात पूरी हुई', en: 'Today\'s talk is done' },
  closingLine: {
    hinglish: 'Achha laga aapse baat karke. Kal subah phir milenge.',
    hindi: 'अच्छा लगा आपसे बात करके। कल सुबह फिर मिलेंगे।',
    en: 'It was good to talk with you. We will meet again tomorrow morning.',
  },
  goHome: { hinglish: 'Ghar jaiye', hindi: 'घर जाइए', en: 'Go home' },
  thoughtTitle: { hinglish: 'Aaj ka vichaar', hindi: 'आज का विचार', en: "Today's thought" },
  twoLines: { hinglish: 'Do panktiyan', hindi: 'दो पंक्तियाँ', en: 'Two lines' },
  forEvening: { hinglish: 'Aaj shaam ke liye', hindi: 'आज शाम के लिए', en: 'For this evening' },
  willRemind: { hinglish: 'Yaad dilaunga', hindi: 'याद दिलाऊँगा', en: "I'll remind you" },
  blessCta: { hinglish: 'Kisi apne ko aashirvaad bhejiye', hindi: 'किसी अपने को आशीर्वाद भेजिए', en: 'Send a blessing to someone dear' },
  blessTitle: { hinglish: 'Kisi apne ko aashirvaad', hindi: 'किसी अपने को आशीर्वाद', en: 'A blessing for someone dear' },
  blessBody: {
    hinglish: 'Vyasa Ji unka naam lekar, apni awaaz mein aashirvaad denge. Aap use WhatsApp par bhej payenge.',
    hindi: 'व्यास जी उनका नाम लेकर, अपनी आवाज़ में आशीर्वाद देंगे। आप उसे WhatsApp पर भेज पाएँगे।',
    en: 'Vyasa Ji will bless them by name, in his own voice. You can then send it on WhatsApp.',
  },
  blessWho: { hinglish: 'Kiske liye?', hindi: 'किसके लिए?', en: 'For whom?' },
  blessWhoMissing: { hinglish: 'Pehle unka naam likhiye.', hindi: 'पहले उनका नाम लिखिए।', en: 'Please write their name first.' },
  blessMake: { hinglish: 'Aashirvaad banaiye', hindi: 'आशीर्वाद बनाइए', en: 'Make the blessing' },
  blessMaking: { hinglish: 'Vyasa Ji bol rahe hain…', hindi: 'व्यास जी बोल रहे हैं…', en: 'Vyasa Ji is speaking…' },
  blessMakingFor: { hinglish: 'ke liye aashirvaad ban raha hai', hindi: 'के लिए आशीर्वाद बन रहा है', en: '— your blessing is being made' },
  blessStep1: { hinglish: 'Vyasa Ji shabd chun rahe hain…', hindi: 'व्यास जी शब्द चुन रहे हैं…', en: 'Vyasa Ji is choosing the words…' },
  blessStep2: { hinglish: 'Ab apni awaaz mein bol rahe hain…', hindi: 'अब अपनी आवाज़ में बोल रहे हैं…', en: 'Now saying it in his own voice…' },
  blessStep3: { hinglish: 'Bas ho gaya…', hindi: 'बस हो गया…', en: 'Almost ready…' },
  blessWait: { hinglish: 'Isme 10–15 second lagte hain.', hindi: 'इसमें 10–15 सेकंड लगते हैं।', en: 'This takes 10–15 seconds.' },
  blessReady: { hinglish: 'ke liye aashirvaad taiyaar hai', hindi: 'के लिए आशीर्वाद तैयार है', en: '— your blessing is ready' },
  blessShare: { hinglish: 'WhatsApp par bhejiye', hindi: 'WhatsApp पर भेजिए', en: 'Send on WhatsApp' },
  blessFailed: { hinglish: 'Abhi aashirvaad ban nahi paaya. Thodi der mein phir kijiye.', hindi: 'अभी आशीर्वाद बन नहीं पाया। थोड़ी देर में फिर कीजिए।', en: 'Could not make the blessing right now. Please try again shortly.' },
  sendBlessing: { hinglish: 'Aashirvaad bhejiye', hindi: 'आशीर्वाद भेजिए', en: 'Send a blessing' },
  day: { hinglish: 'Din', hindi: 'दिन', en: 'Day' },

  talkNow: { hinglish: 'Abhi baat kijiye', hindi: 'अभी बात कीजिए', en: 'Talk now' },
  playingTanpura: { hinglish: 'taanpura baja rahe hain…', hindi: 'तानपुरा बजा रहे हैं…', en: 'playing the tanpura…' },
  yourDay: { hinglish: 'Aaj ka din', hindi: 'आज का दिन', en: 'Your day' },
  navToday: { hinglish: 'Aaj', hindi: 'आज', en: 'Today' },
  navAbout: { hinglish: 'Aapke baare mein', hindi: 'आपके बारे में', en: 'About you' },
  navSettings: { hinglish: 'Settings', hindi: 'सेटिंग्स', en: 'Settings' },

  aboutTitle: { hinglish: 'Aapke baare mein', hindi: 'आपके बारे में', en: 'About you' },
  aboutLead: { hinglish: 'Jo theek na lage, hata dijiye.', hindi: 'जो ठीक न लगे, हटा दीजिए।', en: 'Remove anything that does not feel right.' },
  forget: { hinglish: 'Bhool jaiye', hindi: 'भूल जाइए', en: 'Forget' },
  forgetAll: { hinglish: 'Sab bhool jaiye', hindi: 'सब भूल जाइए', en: 'Forget everything' },
  forgetHint: { hinglish: 'Call par kahiye: "Yeh baat bhool jaiye"', hindi: 'कॉल पर कहिए: "यह बात भूल जाइए"', en: 'On a call, say: "Forget this"' },
  allForgotten: { hinglish: 'Sab bhool gaya. Kal phir milte hain.', hindi: 'सब भूल गया। कल फिर मिलते हैं।', en: 'All forgotten. See you tomorrow.' },

  settingsTitle: { hinglish: 'Settings', hindi: 'सेटिंग्स', en: 'Settings' },
  callTime: { hinglish: 'Roz baat ka samay', hindi: 'रोज़ बात का समय', en: 'Daily talk time' },
  morning: { hinglish: 'Subah', hindi: 'सुबह', en: 'Morning' },
  language: { hinglish: 'Bhasha', hindi: 'भाषा', en: 'Language' },
  langNote: {
    hinglish: 'Vyasa Ji Hindi aur English mila kar baat karenge',
    hindi: 'व्यास जी हिंदी में बात करेंगे',
    en: 'Vyasa Ji will speak in English',
  },
  tellMe: { hinglish: 'Aaj ke din mein bataiye', hindi: 'आज के दिन में बताइए', en: 'Include in your day' },
  optTithi: { hinglish: 'Tithi aur panchang', hindi: 'तिथि और पंचांग', en: 'Tithi and panchang' },
  optRahu: { hinglish: 'Rahu kaal', hindi: 'राहु काल', en: 'Rahu kaal' },
  optRem: { hinglish: 'Aaj kya yaad rakhna hai', hindi: 'आज क्या याद रखना है', en: 'What to remember today' },
  optFaith: { hinglish: 'Bhakti aur shlok', hindi: 'भक्ति और श्लोक', en: 'Faith content' },
  optFood: { hinglish: 'Aaj kya khaayein', hindi: 'आज क्या खाएँ', en: 'What to eat today' },
  saved: { hinglish: 'Save ho gaya', hindi: 'सेव हो गया', en: 'Saved' },

  blessingFor: { hinglish: 'aapke liye ek sandesh', hindi: 'आपके लिए एक संदेश', en: 'a message for you' },
  blessingSent: { hinglish: 'ne aapke liye Vyasa Ji se aashirvaad bheja hai', hindi: 'ने आपके लिए व्यास जी से आशीर्वाद भेजा है', en: 'sent you a blessing from Vyasa Ji' },
  listen: { hinglish: 'Aashirvaad suniye', hindi: 'आशीर्वाद सुनिए', en: 'Listen to the blessing' },
  wantCall: { hinglish: 'Mujhe bhi roz subah call chahiye', hindi: 'मुझे भी रोज़ सुबह कॉल चाहिए', en: 'I want a morning call too' },
  sendToParents: { hinglish: 'Mummy-Papa ke liye bhejiye', hindi: 'मम्मी-पापा के लिए भेजिए', en: 'Send it to Mummy-Papa' },
  trust: { hinglish: '21 din muft · Koi app nahi · Baatein sirf aapki', hindi: '21 दिन मुफ़्त · कोई ऐप नहीं · बातें सिर्फ़ आपकी', en: '21 days free · No app · Your words stay yours' },

  giftTitle: { hinglish: 'Mummy-Papa ki subah ko thoda sukoon dijiye', hindi: 'मम्मी-पापा की सुबह को थोड़ा सुकून दीजिए', en: 'Give Mummy-Papa a calmer morning' },
  forWhom: { hinglish: 'Kiske liye?', hindi: 'किसके लिए?', en: 'For whom?' },
  theirName: { hinglish: 'Unka naam', hindi: 'उनका नाम', en: 'Their name' },
  yourName: { hinglish: 'Aapka naam', hindi: 'आपका नाम', en: 'Your name' },
  theirNumber: { hinglish: 'Unka WhatsApp number', hindi: 'उनका WhatsApp नंबर', en: 'Their WhatsApp number' },
  consent: { hinglish: 'Maine unse pooch liya hai, woh raazi hain', hindi: 'मैंने उनसे पूछ लिया है, वे राज़ी हैं', en: 'I have asked them and they agree' },
  giftCta: { hinglish: 'Vyasa Ji se sandesh bhejiye', hindi: 'व्यास जी से संदेश भेजिए', en: 'Send a message from Vyasa Ji' },
  giftDone: { hinglish: 'Sandesh chala gaya', hindi: 'संदेश चला गया', en: 'Message sent' },
  giftDoneBody: {
    hinglish: 'Unhe WhatsApp par Vyasa Ji ki awaaz mein sandesh mila hai. Unki baatein sirf unki rahengi.',
    hindi: 'उन्हें WhatsApp पर व्यास जी की आवाज़ में संदेश मिला है। उनकी बातें सिर्फ़ उनकी रहेंगी।',
    en: 'They got a voice message from Vyasa Ji on WhatsApp. Their words will stay theirs.',
  },
  goBack: { hinglish: 'Wapas jaiye', hindi: 'वापस जाइए', en: 'Go back' },

  keyNotSet: { hinglish: 'key set nahi', hindi: 'key सेट नहीं', en: 'key not set' },
  demoMode: { hinglish: 'Demo mode: backend se juda nahi', hindi: 'डेमो मोड: बैकएंड से जुड़ा नहीं', en: 'Demo mode: backend not connected' },
} as const

export type Key = keyof typeof dict

type Ctx = { lang: Language; setLang: (l: Language) => void; t: <K extends Key>(k: K) => (typeof dict)[K]['hinglish'] }
const I18n = createContext<Ctx | null>(null)
const LANG_KEY = 'vj.lang'

export function I18nProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Language>('hinglish')
  useEffect(() => {
    try {
      const saved = localStorage.getItem(LANG_KEY) as Language | null
      // Read after hydration so server HTML (Hinglish) and first client render match.
      // eslint-disable-next-line react-hooks/set-state-in-effect
      if (saved === 'hinglish' || saved === 'hindi' || saved === 'en') setLangState(saved)
    } catch {
      /* ignore */
    }
  }, [])
  useEffect(() => {
    document.documentElement.lang = lang === 'en' ? 'en' : 'hi'
  }, [lang])
  const setLang = useCallback((l: Language) => {
    setLangState(l)
    try {
      localStorage.setItem(LANG_KEY, l)
    } catch {
      /* ignore */
    }
  }, [])
  const t = useCallback(<K extends Key>(k: K) => dict[k][lang] as (typeof dict)[K]['hinglish'], [lang])
  return <I18n.Provider value={{ lang, setLang, t }}>{children}</I18n.Provider>
}

export function useT() {
  const c = useContext(I18n)
  if (!c) throw new Error('useT outside I18nProvider')
  return c
}
