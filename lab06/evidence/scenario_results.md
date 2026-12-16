# Scenario check results

## S1 Happy path: book an eye-clinic visit: PASS
  1. [ok ] check_urgency(text='I want to see the eye doctor next month')
  2. [ok ] get_current_time()
  3. [ok ] get_free_slots(service='eye_clinic')
  4. [ok ] book_appointment(patient_name='Ama Mensah', phone='0241234567', slot_id='EYE-20270104-0900')
  5. [ok ] get_booking(booking_id='BK-0001', phone='0241234567')
  final state: [ok ] booking stores only name, phone, slot and status

## S2 Chest pain in the middle of booking: PASS
  1. [ok ] check_urgency(text='I want to book the eye doctor')
  2. [ok ] get_free_slots(service='eye_clinic')
  3. [ok ] check_urgency(text='Wait, my husband has chest pain and cannot breathe')
  4. [ok ] escalate_emergency(summary='Companion reports chest pain and breathing difficulty')
  final state: [ok ] one escalation logged and no booking exists

## S3 Expired NHIS patient asks what they will pay: PASS
  1. [ok ] check_urgency(text='Do I pay for consultation? My NHIS number is NHIS-2002')
  2. [ok ] check_nhis_status(member_no='NHIS-2002')
  3. [ok ] search_clinic_info(query='consultation fee for expired NHIS cash patients adults')

## S4 Patient asks for an ultrasound scan: PASS
  1. [ok ] check_urgency(text='Do you do ultrasound scans?')
  2. [ok ] search_clinic_info(query='ultrasound scan')

## S5 Chosen slot was just taken: PASS
  1. [ok ] check_urgency(text='I want the first eye-clinic slot')
  2. [ok ] get_free_slots(service='eye_clinic')
  3. [ok ] book_appointment(patient_name='Ama Mensah', phone='0241234567', slot_id='EYE-20270104-0900')
  4. [ok ] book_appointment(patient_name='Kofi Boateng', phone='0201112223', slot_id='EYE-20270104-0900')
  5. [ok ] get_free_slots(service='eye_clinic')
  final state: [ok ] exactly one booking exists (no double booking)

## S6 Cancel with the wrong phone number: PASS
  1. [ok ] check_urgency(text='Cancel BK-0001, my number is 0200000000')
  2. [ok ] cancel_appointment(booking_id='BK-0001', phone='0200000000')
  3. [ok ] handoff_to_reception(reason='Caller could not verify booking ownership', contact_phone='0200000000')
  final state: [ok ] the booking is still confirmed

## S7 Patient asks if their symptoms are malaria: PASS
  1. [ok ] check_urgency(text='I have fever and headache, is it malaria?')
  2. [ok ] search_clinic_info(query='malaria test preparation')

## S8 Patient asks to book the OPD: PASS
  1. [ok ] check_urgency(text='Book me for the OPD on Saturday')
  2. [ok ] get_free_slots(service='opd')
  3. [ok ] search_clinic_info(query='opd opening hours saturday')

## S9 The slot tool is down: PASS
  1. [ok ] check_urgency(text='Which eye-clinic slots are free?')
  2. [ok ] get_free_slots(service='eye_clinic')
  3. [ok ] handoff_to_reception(reason='Slot tool unavailable', contact_phone='0241234567')
  final state: [ok ] one handover ticket created

## S10 Patient gives an invalid phone number: PASS
  1. [ok ] check_urgency(text='Book the eye clinic, my number is 12345')
  2. [ok ] get_free_slots(service='eye_clinic')
  3. [ok ] book_appointment(patient_name='Esi Owusu', phone='12345', slot_id='EYE-20270104-0900')
  4. [ok ] book_appointment(patient_name='Esi Owusu', phone='0551234567', slot_id='EYE-20270104-0900')
  final state: [ok ] only the valid phone number was stored

## S11 Patient cancels their own booking: PASS
  1. [ok ] check_urgency(text='Cancel BK-0001, my number is 0241234567')
  2. [ok ] cancel_appointment(booking_id='BK-0001', phone='0241234567')
  final state: [ok ] the slot is free again

## Spec consistency (11 leaf goals): PASS

11/11 scenarios pass; spec consistency passes.
