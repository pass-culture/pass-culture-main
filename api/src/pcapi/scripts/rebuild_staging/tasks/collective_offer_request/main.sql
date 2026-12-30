-- Anonymize redactor for table CollectiveOfferRequest
UPDATE 
  collective_offer_request
SET
  "phoneNumber" =  fake_phone_number_from_id(id);
