-- ============================================================
-- Seed demo (lokal/demo saja): 1 buyer, 2 UMKM, 5 produk berbahasa Inggris.
-- Password semua akun demo: Demo12345!  (JANGAN dipakai di produksi)
-- Idempoten: ON CONFLICT DO NOTHING dengan UUID tetap.
-- ============================================================
INSERT INTO users (id, full_name, email, password, role) VALUES
 ('d0000000-0000-4000-8000-000000000001', 'Gayo Highland Coffee', 'umkm.kopi@demo.nusantaraexport.id',
  '$2b$12$ko090JNMqteIf.9fPZcu8./G0Ri6UnbSYod7NRdGRWAa5v/PdaPUi', 'umkm'),
 ('d0000000-0000-4000-8000-000000000002', 'Jepara Craft Studio', 'umkm.kayu@demo.nusantaraexport.id',
  '$2b$12$ko090JNMqteIf.9fPZcu8./G0Ri6UnbSYod7NRdGRWAa5v/PdaPUi', 'umkm'),
 ('d0000000-0000-4000-8000-000000000003', 'Berlin Bean Import GmbH', 'buyer@demo.nusantaraexport.id',
  '$2b$12$ko090JNMqteIf.9fPZcu8./G0Ri6UnbSYod7NRdGRWAa5v/PdaPUi', 'buyer')
ON CONFLICT (id) DO NOTHING;

INSERT INTO marketplace_products
 (id, user_id, name, hs_code, category, description, price_usd, min_order_qty, location, lead_time, packaging, status, seller_name)
VALUES
 ('e0000000-0000-4000-8000-000000000001', 'd0000000-0000-4000-8000-000000000001',
  'Gayo Arabica Roasted Coffee 250g', '0901.21', 'Coffee',
  'Single-origin Arabica from the Gayo highlands, Aceh. Medium roast, whole bean or ground.',
  8.50, '500 kg', 'Aceh Tengah, Indonesia', '21 days', 'Aluminium foil stand-up pouch 250 g', 'active', 'Gayo Highland Coffee'),
 ('e0000000-0000-4000-8000-000000000002', 'd0000000-0000-4000-8000-000000000001',
  'Gayo Arabica Green Beans Grade 1', '0901.11', 'Coffee',
  'Wet-hulled green coffee beans, screen 16+, moisture max 12.5%.',
  5.20, '1 ton', 'Aceh Tengah, Indonesia', '30 days', 'Jute bag 60 kg with GrainPro liner', 'active', 'Gayo Highland Coffee'),
 ('e0000000-0000-4000-8000-000000000003', 'd0000000-0000-4000-8000-000000000001',
  'Ground Ginger Powder', '0910.12', 'Spices',
  'Sun-dried Indonesian ginger, finely ground, no additives.',
  4.10, '200 kg', 'Aceh Tengah, Indonesia', '14 days', 'Kraft paper bag 1 kg', 'active', 'Gayo Highland Coffee'),
 ('e0000000-0000-4000-8000-000000000004', 'd0000000-0000-4000-8000-000000000002',
  'Hand-carved Teak Serving Tray', '4420.90', 'Handicraft',
  'Hand-carved from legally sourced teak (SVLK). Food-safe finish.',
  18.00, '100 pcs', 'Jepara, Indonesia', '45 days', 'Individual carton box, fumigated pallet', 'active', 'Jepara Craft Studio'),
 ('e0000000-0000-4000-8000-000000000005', 'd0000000-0000-4000-8000-000000000002',
  'Carved Wooden Wall Ornament', '4420.90', 'Handicraft',
  'Traditional Jepara floral carving, mahogany wood, 40 x 60 cm.',
  32.00, '50 pcs', 'Jepara, Indonesia', '45 days', 'Bubble wrap + carton, ISPM-15 pallet', 'active', 'Jepara Craft Studio')
ON CONFLICT (id) DO NOTHING;
