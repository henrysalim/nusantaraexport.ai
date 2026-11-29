-- Profil buyer demo untuk matchmaking (lokal/demo saja). Idempoten.
INSERT INTO marketplace_buyers (id, user_id, company_name, country, country_code, contact_email,
    target_categories, interested_hs_codes, annual_volume_usd, is_verified, notes) VALUES
 ('f0000000-0000-4000-8000-000000000001', 'd0000000-0000-4000-8000-000000000003', 'Berlin Bean Import GmbH',
  'Germany', 'de', 'buyer@demo.nusantaraexport.id', '["Coffee"]', '["0901"]', 450000, TRUE,
  'Specialty coffee roaster sourcing single-origin Arabica and green beans from Southeast Asia.'),
 ('f0000000-0000-4000-8000-000000000002', NULL, 'Tokyo Home Living Co.', 'Japan', 'jp', NULL,
  '["Handicraft"]', '["4420"]', 200000, TRUE,
  'Home decor retailer looking for hand-carved wooden trays and wall ornaments.'),
 ('f0000000-0000-4000-8000-000000000003', NULL, 'Amsterdam Spice Traders', 'Netherlands', 'nl', NULL,
  '["Spices"]', '["0910"]', 150000, FALSE,
  'Wholesaler of dried spices and ginger powder for EU food manufacturers.')
ON CONFLICT (id) DO NOTHING;
