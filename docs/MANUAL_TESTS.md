# Manual tests (you run these after each phase's GATE REPORT)
Log results in docs/MANUAL_TEST_LOG.md (date, pass/fail, notes, device). A phase is approved only when all its items pass or each failure has a written decision.

## P0: Foundations
- [ ] Open the deployed URL on your phone: frontend loads, /api/health shows OK.
- [ ] In the Gnani playground, hear the Timbre voices you plan to use (v3.0 and v2.5) in English, Hindi, Bengali. Note names and quality in GNANI_NOTES.md.
- [ ] Run the language spike on 3 clips per language, including 2 code-mixed. Read the transcripts yourself: right script? obvious errors?
- [ ] Hear how Timbre reads one Hinglish and one Benglish sentence. Decide the reply-voice strategy.
- [ ] Check Gnani credit balance before and after: one STT clip of known length and one TTS text of known characters. Write the cost per STT minute and per 1,000 TTS characters in GNANI_NOTES.md.
- [ ] Compare the dashboard balance with GET /api/admin/credits; they should roughly agree.
- [ ] Confirm API key is not visible in the browser dev tools network tab or page source.

## P1: Engine core (Hinglish + English)
- [ ] Type 10 Hinglish and 5 English orders in the simulator, including paune/sawa/dhai sau/dedh. Every order row matches what you meant.
- [ ] Give an incomplete order ("ek cake chahiye"): it asks one question at a time.
- [ ] Say yes to the read-back; say no and correct one field; check the row updates.
- [ ] Refresh the page and restart the backend: orders still there.

## P2: Owner loop
- [ ] Customer pane: place an order. Customer sees "will confirm with owner". Owner pane shows the order.
- [ ] Owner by voice: accept with a time; check read-back wording; say yes; customer gets the right ETA.
- [ ] Owner by voice: "order tayyar hai, customer ko bolo delivery boy 20 mins mein delivery kar dega". Check the customer message says 20 minutes and delivery.
- [ ] Owner says an item is unavailable: customer is offered alternatives.
- [ ] Two active orders, owner says "ready": agent asks which one.
- [ ] Owner says nothing for 3 and 10 minutes (use the demo fast-clock setting): nudge, then customer busy notice. No invented answer.
- [ ] Listen to every voice message end to end: clear, correct numbers, natural pace.
- [ ] Do it all with the tap buttons too (fallback works).

## P3: WhatsApp + persistent deploy
- [ ] From a second phone (a verified recipient), send a Hindi/Hinglish voice note: order appears, you get a spoken confirmation voice note that plays in WhatsApp.
- [ ] Send a Bengali voice note and a text message.
- [ ] Owner phone sends a voice command by WhatsApp: it is treated as an owner command, not an order.
- [ ] An unlisted number cannot act as owner.
- [ ] Wait past 24 hours or simulate it: the panel shows "needs template" instead of failing.
- [ ] Redeploy or restart the backend mid-order: nothing lost, reminders still fire.
- [ ] Check logs: no full phone numbers, no keys.

## P3b: Call agent (Gnani Agent Builder)
- [ ] Note the agent dashboard credits before and after each real call (it started at 20) and write the unit (rupees or minutes) in GNANI_NOTES.md. Plan the number of real calls from that.
- [ ] Before any code: whitelist your number, trigger a dashboard test call, hear the agent. Note voice quality and latency.
- [ ] Confirm with Gnani that Dynamic Messages is enabled for your bot.
- [ ] Owner marks an order ready: your phone rings, the greeting names the right order and ETA, in the customer's language.
- [ ] Ask the agent something off-script ("kitne ka hai?", "kya main change kar sakta hoon?"): it must NOT invent an answer; it says the shop will call back.
- [ ] Do not answer: you get the WhatsApp/text fallback exactly once.
- [ ] Answer and confirm, then ask for a callback on another order: order state updates correctly.
- [ ] Try triggering for a number that is not on the allowlist: nothing is called, a clear error is shown.
- [ ] CALLS_ENABLED=false: no call is placed.
- [ ] Check the dashboard: calls logged, credit cost per call, transcripts match what you heard. Compare with /api/admin/credits.
- [ ] (Stage C) "call me" order in Hinglish, then Bengali: note every misunderstanding and the latency per turn.

## P4: Languages
- [ ] Native-speaker review (Bengali, Hindi): review all test sentences, lexicon entries and customer templates. Mark each cleared or fix it. Do this with a real speaker, not by guessing.
- [ ] Speak 5 real orders per language (record 2 people each if you can). Note which fail and why.
- [ ] Listen to one reply per language: pronunciation of numbers, names, item words.
- [ ] Switch language mid-conversation: reply follows the customer.

## P5: UI + eval
- [ ] Owner panel on a tablet or large phone: board readable at arm's length, buttons easy to hit with a wet or floury finger.
- [ ] Customer tracker on a low-end Android phone with Chrome and on throttled 3G: loads in a few seconds, timeline animates, no jank.
- [ ] Bengali and Hindi text render correctly everywhere (no boxes, no clipped matras).
- [ ] Turn on reduced motion in the OS: animations calm down.
- [ ] Accuracy page: numbers look plausible; spot-check three results against the raw transcripts yourself.
- [ ] Screen-reader pass on the tracker (TalkBack): status is announced.

## P6: Pilot
- [ ] Get consent, explain it is a prototype, use only volunteer numbers (max 5 on the test number). Never show full numbers on screen.
- [ ] Visit 2 owners (a bakery and a cafe or restaurant). Let them speak commands in their own words; note every misunderstanding.
- [ ] Customers place 3 orders each by voice note; owners respond by voice. Record: prep-time estimate vs actual, follow-up "where is my order" messages, owner and customer one-line quotes.
- [ ] Ask each owner: would you use this tomorrow, and what is the first thing you would change?
- [ ] Verify audio purge: old voice notes disappear after the retention window.

## P7: Submission
- [ ] Set DEMO_MODE=true on the deployed app: sample buttons work from cache, labelled as cached, live calls stop when the demo budget is spent.
- [ ] Fresh clone on another machine: README steps work, no keys committed.
- [ ] Deployed demo works end to end from a phone on mobile data, in all five languages.
- [ ] Video: under 60 seconds, simulated calls labelled, no full phone numbers, real owner or realistic shop noise, the numbers slide matches the eval page.
- [ ] Writeup clearly separates Gnani parts from non-Gnani parts and states limits and the small pilot sample.
- [ ] LinkedIn/X posts published early with #GreatIndianAIInternshipChallenge and #GnaniAI; nominate them in the submission.
- [ ] Check the organisers' rules page once more for data and submission requirements.
