"""
Vet-reviewed species knowledge base, clinical triage rules, breed catalog,
nutrition formulas, vaccination schedules, training plans, and emergency routing
for Furry Friend.
"""

from __future__ import annotations

SPECIES_CATALOG = {
    "dog": {
        "label": "Dog",
        "plural": "Dogs",
        "avg_temp": "101.0–102.5°F (38.3–39.2°C)",
        "life_stages": {
            "juvenile": "Puppy (0–12 months): Rapid growth, teething, core vaccine series every 3–4 weeks until 16 weeks, critical socialization window (8–16 weeks).",
            "adult": "Adult (1–7 years): Annual wellness exam, dental brushing, consistent exercise matched to breed energy, parasite prevention year-round.",
            "senior": "Senior (7+ years, 5+ for giant breeds): Bi-annual vet checks, joint support, cognitive enrichment, monitor drinking/urination and lumps."
        },
        "breeds": [
            {"id": "golden_retriever", "name": "Golden Retriever", "energy": "High", "grooming": "Moderate-High (daily brush during shed)", "size": "Large (25–34 kg)", "watchouts": "Hip/elbow dysplasia, ear infections, skin allergies, heart health"},
            {"id": "labrador_retriever", "name": "Labrador Retriever", "energy": "High", "grooming": "Moderate (weekly brush)", "size": "Large (25–36 kg)", "watchouts": "Obesity prone, hip/elbow dysplasia, ear infections, exercise-induced collapse"},
            {"id": "german_shepherd", "name": "German Shepherd", "energy": "Very High", "grooming": "High (heavy seasonal shed)", "size": "Large (22–40 kg)", "watchouts": "Hip dysplasia, degenerative myelopathy, bloat (GDV), sensitive digestion"},
            {"id": "french_bulldog", "name": "French Bulldog", "energy": "Low-Moderate", "grooming": "Low (clean facial folds)", "size": "Small (8–13 kg)", "watchouts": "Brachycephalic airway syndrome (heat sensitivity), skin fold dermatitis, spinal IVDD"},
            {"id": "poodle", "name": "Poodle", "energy": "High", "grooming": "High (clip every 4–6 weeks)", "size": "Toy–Standard (3–32 kg)", "watchouts": "Ear infections, progressive retinal atrophy, patellar luxation, bloat (Standard)"},
            {"id": "beagle", "name": "Beagle", "energy": "High", "grooming": "Low-Moderate", "size": "Small-Medium (9–14 kg)", "watchouts": "Obesity, ear infections, hypothyroidism, epilepsy"},
            {"id": "siberian_husky", "name": "Siberian Husky", "energy": "Very High", "grooming": "High (blows coat 2x/year)", "size": "Medium-Large (16–27 kg)", "watchouts": "Zinc-responsive dermatosis, cataracts, hip dysplasia, heat intolerance"},
            {"id": "corgi", "name": "Pembroke Welsh Corgi", "energy": "Moderate-High", "grooming": "Moderate-High", "size": "Small-Medium (10–14 kg)", "watchouts": "IVDD (back protection), obesity, hip dysplasia, degenerative myelopathy"},
            {"id": "dachshund", "name": "Dachshund", "energy": "Moderate", "grooming": "Low-Moderate", "size": "Small (4–14 kg)", "watchouts": "IVDD (avoid stairs/jumping), dental disease, obesity"},
            {"id": "shih_tzu", "name": "Shih Tzu", "energy": "Low-Moderate", "grooming": "High (daily facial & coat care)", "size": "Small (4–7 kg)", "watchouts": "Eye ulcers/proptosis, brachycephalic breathing, dental crowding"},
            {"id": "pomeranian", "name": "Pomeranian", "energy": "Moderate", "grooming": "High (double coat)", "size": "Toy (1.5–3.5 kg)", "watchouts": "Collapsing trachea, patellar luxation, dental disease, hypoglycemia in puppies"},
            {"id": "border_collie", "name": "Border Collie", "energy": "Very High", "grooming": "Moderate", "size": "Medium (14–20 kg)", "watchouts": "MDR1 drug sensitivity, hip dysplasia, obsessive herding behaviors"},
            {"id": "rottweiler", "name": "Rottweiler", "energy": "Moderate-High", "grooming": "Low", "size": "Large (35–60 kg)", "watchouts": "Cruciate ligament tears, hip/elbow dysplasia, osteosarcoma, parvovirus sensitivity"},
            {"id": "pug", "name": "Pug", "energy": "Low", "grooming": "Moderate (clean wrinkles daily)", "size": "Small (6–8 kg)", "watchouts": "Brachycephalic airway syndrome, overheating, eye injuries, obesity"},
            {"id": "mixed_dog", "name": "Mixed Breed Dog", "energy": "Varies", "grooming": "Varies", "size": "Varies", "watchouts": "Tailor preventive screening to adult size and visible coat/muzzle traits"}
        ]
    },
    "cat": {
        "label": "Cat",
        "plural": "Cats",
        "avg_temp": "100.5–102.5°F (38.1–39.2°C)",
        "life_stages": {
            "juvenile": "Kitten (0–12 months): FVRCP & Rabies series, litter box consistency, high-protein kitten diet, safe vertical play.",
            "adult": "Adult (1–10 years): Hydration monitoring (wet food helps urinary health), yearly dental & weight check, vertical scratching enrichment.",
            "senior": "Senior (10+ years): Bi-annual kidney/thyroid bloodwork, low-entry litter boxes for arthritis, monitor weight loss or increased thirst."
        },
        "breeds": [
            {"id": "persian", "name": "Persian", "energy": "Low", "grooming": "Very High (daily combing & eye wiping)", "size": "Medium (3–5.5 kg)", "watchouts": "PKD (kidney cysts), tear staining, brachycephalic breathing, hairballs"},
            {"id": "siamese", "name": "Siamese", "energy": "High", "grooming": "Low", "size": "Medium (3–5 kg)", "watchouts": "Asthma/bronchial disease, dental gingivitis, pica (wool-sucking)"},
            {"id": "maine_coon", "name": "Maine Coon", "energy": "Moderate-High", "grooming": "High", "size": "Large (5–11 kg)", "watchouts": "Hypertrophic cardiomyopathy (HCM), hip dysplasia, spinal muscular atrophy"},
            {"id": "ragdoll", "name": "Ragdoll", "energy": "Low-Moderate", "grooming": "Moderate-High", "size": "Large (4.5–9 kg)", "watchouts": "HCM, bladder stones, hairballs"},
            {"id": "british_shorthair", "name": "British Shorthair", "energy": "Low-Moderate", "grooming": "Moderate (weekly brush)", "size": "Medium-Large (4–8 kg)", "watchouts": "Obesity, HCM, PKD"},
            {"id": "bengal", "name": "Bengal", "energy": "Very High", "grooming": "Low", "size": "Medium-Large (4–7 kg)", "watchouts": "Needs intense vertical & puzzle enrichment, HCM, PRA"},
            {"id": "sphynx", "name": "Sphynx", "energy": "High", "grooming": "High (weekly skin wipe/bath & ear clean)", "size": "Medium (3–5 kg)", "watchouts": "Sunburn/cold sensitivity, HCM, skin oil buildup"},
            {"id": "scottish_fold", "name": "Scottish Fold", "energy": "Low-Moderate", "grooming": "Moderate", "size": "Medium (3–6 kg)", "watchouts": "Osteochondrodysplasia (joint/cartilage pain), ear mites/wax"},
            {"id": "tabby_dsh", "name": "Tabby / Domestic Shorthair", "energy": "Moderate", "grooming": "Low", "size": "Medium (3.5–5.5 kg)", "watchouts": "Obesity, urinary tract crystals (FLUTD), dental tartar"},
            {"id": "abyssinian", "name": "Abyssinian", "energy": "Very High", "grooming": "Low", "size": "Medium (3–5 kg)", "watchouts": "Gingivitis/periodontal disease, patellar luxation, PRA"}
        ]
    },
    "rabbit": {
        "label": "Rabbit",
        "plural": "Rabbits",
        "avg_temp": "101.3–104.0°F (38.5–40.0°C)",
        "life_stages": {
            "juvenile": "Kit/Young (0–6 months): Unlimited alfalfa hay until 6 months, transition to timothy hay, spay/neuter around 4–6 months to prevent uterine cancer/spraying.",
            "adult": "Adult (6 months–5 years): 80%+ unlimited timothy/orchard hay, measured pellets, daily leafy greens, watch closely for GI stasis (not eating/pooping > 12 hrs is urgent).",
            "senior": "Senior (5+ years): Monitor hock sores, arthritis, dental spurs, and kidney/bladder sludge."
        },
        "breeds": [
            {"id": "holland_lop", "name": "Holland Lop", "energy": "Moderate", "grooming": "Moderate", "size": "Small (1.3–1.8 kg)", "watchouts": "Ear infections (lop ears), malocclusion (dental), GI stasis"},
            {"id": "netherland_dwarf", "name": "Netherland Dwarf", "energy": "Moderate-High", "grooming": "Low-Moderate", "size": "Tiny (0.9–1.2 kg)", "watchouts": "Dental malocclusion (short jaw), sensitive to stress/GI stasis"},
            {"id": "lionhead", "name": "Lionhead", "energy": "Moderate", "grooming": "High (mane brushing)", "size": "Small (1.1–1.7 kg)", "watchouts": "Wool block / GI stasis from grooming fur, dental checks"},
            {"id": "rex", "name": "Rex", "energy": "Moderate", "grooming": "Low (velvet coat)", "size": "Medium (3.4–4.5 kg)", "watchouts": "Sore hocks (needs soft padded flooring), obesity"},
            {"id": "flemish_giant", "name": "Flemish Giant", "energy": "Low-Moderate", "grooming": "Moderate", "size": "Giant (6–9+ kg)", "watchouts": "Sore hocks, arthritis, heart strain in heat"},
            {"id": "mini_lop", "name": "Mini Lop", "energy": "Moderate", "grooming": "Moderate", "size": "Small-Medium (2–2.8 kg)", "watchouts": "Ear canal wax buildup, dental spurs, GI stasis"},
            {"id": "angora", "name": "Angora Rabbit", "energy": "Low-Moderate", "grooming": "Very High (daily detangling)", "size": "Medium (2.5–5 kg)", "watchouts": "Wool block (fatal GI obstruction if fur ingested), heatstroke"}
        ]
    },
    "bird": {
        "label": "Bird",
        "plural": "Birds",
        "avg_temp": "104.0–107.0°F (40.0–41.6°C)",
        "life_stages": {
            "juvenile": "Fledgling/Young: Transition to balanced pellets + chopped veggies (avoid seed-only diet), gentle step-up training, safe wing/flight proofing.",
            "adult": "Adult: 10–12 hrs uninterrupted dark sleep, foraging enrichment, NO Teflon/PTFE cookware fumes, avocado, chocolate, or candles.",
            "senior": "Senior: Watch perches for bumblefoot, arthritis (padded perches), liver/atherosclerosis checks."
        },
        "breeds": [
            {"id": "budgerigar", "name": "Budgerigar (Budgie)", "energy": "High", "grooming": "Low (mist baths)", "size": "Tiny (30–40 g)", "watchouts": "Fatty liver on seed diets, scaly face mites, respiratory sensitivity"},
            {"id": "cockatiel", "name": "Cockatiel", "energy": "Moderate-High", "grooming": "Low (dusty down feathers)", "size": "Small (80–110 g)", "watchouts": "Night frights, egg binding in females, feather dust"},
            {"id": "african_grey", "name": "African Grey Parrot", "energy": "High (cognitive)", "grooming": "Moderate", "size": "Medium (400–550 g)", "watchouts": "Hypocalcemia, feather plucking from boredom/stress, aspergillosis"},
            {"id": "macaw", "name": "Macaw", "energy": "Very High", "grooming": "Moderate", "size": "Large (900–1500 g)", "watchouts": "Beak/wood chewing needs, proventricular dilatation disease, respiratory air quality"},
            {"id": "canary", "name": "Canary", "energy": "High", "grooming": "Low", "size": "Tiny (15–25 g)", "watchouts": "Air sac mites, overgrown nails, draft sensitivity"},
            {"id": "lovebird", "name": "Lovebird", "energy": "Very High", "grooming": "Low", "size": "Small (45–60 g)", "watchouts": "Territorial nipping, egg binding, PBFD"},
            {"id": "conure", "name": "Conure", "energy": "Very High", "grooming": "Low-Moderate", "size": "Small-Medium (65–130 g)", "watchouts": "Loud vocalization, beak trimming via chew toys, toxic fume sensitivity"}
        ]
    },
    "reptile": {
        "label": "Reptile",
        "plural": "Reptiles",
        "avg_temp": "Ectothermic (species thermal gradient required)",
        "life_stages": {
            "juvenile": "Hatchling/Juvenile: Higher feeding frequency, strict UVB + calcium D3 supplementation to prevent Metabolic Bone Disease (MBD).",
            "adult": "Adult: Verify basking vs cool-side temps with digital probe/IR gun, humidity gauge, safe substrate (avoid loose sand for juveniles).",
            "senior": "Senior: Annual fecal parasite checks, monitor appetite drops vs seasonal brumation."
        },
        "breeds": [
            {"id": "bearded_dragon", "name": "Bearded Dragon", "energy": "Moderate", "grooming": "Low (warm soaks for shed)", "size": "Medium (350–600 g)", "watchouts": "Metabolic Bone Disease (needs linear UVB 10.0), impaction, adenovirus"},
            {"id": "leopard_gecko", "name": "Leopard Gecko", "energy": "Low-Moderate (crepuscular)", "grooming": "Low (humid hide for toe shed)", "size": "Small (50–90 g)", "watchouts": "Stuck toe shed, cryptosporidiosis, calcium deficiency"},
            {"id": "ball_python", "name": "Ball Python", "energy": "Low (nocturnal)", "grooming": "Low (humidity 60–70%)", "size": "Medium (1.2–2.2 kg)", "watchouts": "Feeding strikes (check husbandry temps), respiratory infection, scale rot"},
            {"id": "corn_snake", "name": "Corn Snake", "energy": "Moderate", "grooming": "Low", "size": "Medium (400–900 g)", "watchouts": "Escape artist enclosure locks, regurgitation if handled <48h after meal"},
            {"id": "red_eared_slider", "name": "Red-Eared Slider", "energy": "Moderate", "grooming": "Tank filtration upkeep", "size": "Medium-Large (0.8–2 kg)", "watchouts": "Shell rot, vitamin A deficiency (swollen eyes), water quality"},
            {"id": "chameleon", "name": "Chameleon", "energy": "Low-Moderate", "grooming": "Low (dripper/misting)", "size": "Small-Medium (100–250 g)", "watchouts": "Dehydration (drinks moving droplets), MBD, extreme stress sensitivity"},
            {"id": "crested_gecko", "name": "Crested Gecko", "energy": "Moderate (nocturnal)", "grooming": "Low (humidity 60–80%)", "size": "Small (35–55 g)", "watchouts": "Floppy tail syndrome, calcium sac checks, tail drop (does not regrow)"}
        ]
    },
    "fish": {
        "label": "Fish",
        "plural": "Fish",
        "avg_temp": "Species-dependent (Tropical 75–80°F / Coldwater 65–72°F)",
        "life_stages": {
            "juvenile": "Fry/Juvenile: Gentle filter flow, cycled tank (0 ppm Ammonia, 0 ppm Nitrite, <20 ppm Nitrate), small frequent feedings.",
            "adult": "Adult: Weekly 20–30% dechlorinated water changes, test water parameters first whenever fish looks unwell.",
            "senior": "Mature: Stable temperature & low stress; avoid sudden tank mate additions."
        },
        "breeds": [
            {"id": "betta_fish", "name": "Betta Fish", "energy": "Moderate", "grooming": "Filter + 5+ gal heated tank", "size": "Tiny (5–7 cm)", "watchouts": "Fin rot, swim bladder bloat (overfeeding), ammonia burns, needs 78–80°F"},
            {"id": "goldfish", "name": "Goldfish", "energy": "Moderate-High", "grooming": "High bio-load filtration", "size": "Medium-Large (15–30+ cm)", "watchouts": "Swim bladder disorder, ich, high ammonia production (needs large tank)"},
            {"id": "guppy", "name": "Guppy", "energy": "High", "grooming": "Low", "size": "Tiny (3–6 cm)", "watchouts": "Rapid breeding, fin nipping, columnaris"},
            {"id": "clownfish", "name": "Clownfish", "energy": "Moderate", "grooming": "Marine salinity 1.024–1.026", "size": "Small (8–11 cm)", "watchouts": "Brooklynella, marine ich, salinity swings"},
            {"id": "neon_tetra", "name": "Neon Tetra", "energy": "High (schooling 6+)", "grooming": "Low", "size": "Tiny (3–4 cm)", "watchouts": "Neon tetra disease, stress from small groups (<6), pH shock"},
            {"id": "koi", "name": "Koi", "energy": "High", "grooming": "Pond aeration & filtration", "size": "Large (45–90 cm)", "watchouts": "KHV virus, anchor worms, winter hypoxia"},
            {"id": "angelfish", "name": "Angelfish", "energy": "Moderate", "grooming": "Tall 30+ gal heated tank", "size": "Medium (15 cm tall)", "watchouts": "Hexamita (hole-in-the-head), aggression during spawning"}
        ]
    },
    "small_mammal": {
        "label": "Small Mammal",
        "plural": "Small Mammals",
        "avg_temp": "98–103°F (varies by species)",
        "life_stages": {
            "juvenile": "Young: Gentle hand-taming, solid-surface exercise wheel (never wire rungs), high-quality species-specific pellets.",
            "adult": "Adult: Chew blocks for continuously growing incisors (rodents), daily spot-cleaning, dust baths (chinchillas) or vitamin C (guinea pigs).",
            "senior": "Senior: Monitor teeth overgrowth, bumblefoot, respiratory wheezing (avoid cedar/pine bedding)."
        },
        "breeds": [
            {"id": "syrian_hamster", "name": "Syrian Hamster", "energy": "High (nocturnal)", "grooming": "Low (sand bath, never water)", "size": "Tiny (120–200 g)", "watchouts": "Must be housed alone, wet tail (diarrhea emergency), 10–12 inch wheel"},
            {"id": "guinea_pig", "name": "Guinea Pig", "energy": "Moderate (social pairs)", "grooming": "Moderate-High", "size": "Small (700–1200 g)", "watchouts": "Needs daily Vitamin C (cannot synthesize), URI, bumblefoot, bladder stones"},
            {"id": "ferret", "name": "Ferret", "energy": "Very High", "grooming": "Low (nail trims)", "size": "Small-Medium (0.7–2 kg)", "watchouts": "Insulinoma, adrenal disease, foreign body blockage, distemper vaccine"},
            {"id": "chinchilla", "name": "Chinchilla", "energy": "High (crepuscular)", "grooming": "Volcanic dust bath 2–3x/wk", "size": "Small (450–800 g)", "watchouts": "Heatstroke above 75°F (24°C), dental malocclusion, fur rings"},
            {"id": "hedgehog", "name": "African Pygmy Hedgehog", "energy": "Moderate (nocturnal)", "grooming": "Low (foot baths)", "size": "Small (300–550 g)", "watchouts": "Hibernation attempt if <72°F, Wobbly Hedgehog Syndrome, mites"},
            {"id": "fancy_rat", "name": "Fancy Rat", "energy": "High (social pairs+)", "grooming": "Low", "size": "Small (250–600 g)", "watchouts": "Mycoplasma respiratory infections, mammary tumors (spaying helps)"},
            {"id": "sugar_glider", "name": "Sugar Glider", "energy": "Very High (social)", "grooming": "Low", "size": "Tiny (90–150 g)", "watchouts": "Nutritional osteodystrophy (calcium:phosphorus ratio), self-mutilation if lonely"}
        ]
    }
}

RED_FLAG_KEYWORDS = [
    ("breathing difficulty", "Respiratory Distress"),
    ("difficulty breathing", "Respiratory Distress"),
    ("trouble breathing", "Respiratory Distress"),
    ("hard to breathe", "Respiratory Distress"),
    ("open mouth breathing", "Respiratory Distress"),
    ("gasping", "Respiratory Distress"),
    ("choking", "Airway Obstruction"),
    ("blue gums", "Severe Hypoxia"),
    ("pale gums", "Shock / Internal Bleeding"),
    ("seizure", "Neurological Emergency"),
    ("convuls", "Neurological Emergency"),
    ("fitting", "Neurological Emergency"),
    ("uncontrolled bleeding", "Severe Hemorrhage"),
    ("won't stop bleeding", "Severe Hemorrhage"),
    ("heavy bleeding", "Severe Hemorrhage"),
    ("bleeding heavily", "Severe Hemorrhage"),
    ("poison", "Suspected Toxicity / Poisoning"),
    ("ate chocolate", "Chocolate Toxicity"),
    ("ate grapes", "Grape/Raisin Toxicity (Renal Failure Risk)"),
    ("ate raisins", "Grape/Raisin Toxicity"),
    ("xylitol", "Xylitol Hypoglycemia / Liver Toxicity"),
    ("lily", "Lily Toxicity (Fatal Acute Kidney Failure in Cats)"),
    ("lilies", "Lily Toxicity (Fatal Acute Kidney Failure in Cats)"),
    ("rat poison", "Rodenticide Toxicity"),
    ("antifreeze", "Ethylene Glycol Toxicity"),
    ("ibuprofen", "NSAID Toxicity"),
    ("tylenol", "Acetaminophen Toxicity"),
    ("paracetamol", "Acetaminophen Toxicity"),
    ("bloat", "Suspected Gastric Dilatation-Volvulus (GDV/Bloat)"),
    ("swollen belly", "Suspected GDV / Acute Abdominal Emergency"),
    ("retching", "Non-productive Retching (GDV Risk)"),
    ("can't pee", "Urinary Obstruction (Life-Threatening)"),
    ("unable to urinate", "Urinary Obstruction (Life-Threatening)"),
    ("straining to urinate", "Possible Urinary Obstruction"),
    ("no urine", "Possible Urinary Obstruction"),
    ("collapse", "Collapse / Shock"),
    ("unconscious", "Loss of Consciousness"),
    ("unresponsive", "Unresponsive State"),
    ("heatstroke", "Heatstroke / Hyperthermia"),
    ("hit by car", "Major Trauma"),
    ("car hit", "Major Trauma"),
    ("fell from", "Fall Trauma"),
    ("crushed", "Crush Trauma"),
    ("broken bone", "Fracture / Trauma"),
    ("broken leg", "Fracture / Severe Limb Trauma"),
    ("leg broken", "Fracture / Severe Limb Trauma"),
    ("leg was broken", "Fracture / Severe Limb Trauma"),
    ("broken paw", "Fracture / Paw Trauma"),
    ("broken wing", "Avian Fracture / Wing Trauma"),
    ("broken tail", "Spinal / Tail Fracture Trauma"),
    ("fracture", "Suspected Fracture / Trauma"),
    ("unable to stand", "Severe Mobility / Neurological Emergency"),
    ("cannot stand", "Severe Mobility / Neurological Emergency"),
    ("can't walk", "Severe Mobility / Fracture Emergency"),
    ("cannot walk", "Severe Mobility / Fracture Emergency"),
    ("won't stop bleeding", "Severe Hemorrhage"),
    ("egg bound", "Egg Binding (Avian/Reptile Emergency)"),
    ("not eating or pooping", "Suspected GI Stasis (Critical in Rabbits/Small Mammals)"),
    ("wet tail", "Proliferative Ileitis / Wet Tail (Hamster Emergency)"),
    ("floating upside down", "Severe Swim Bladder / Water Toxicity Crisis"),
    ("prolapse", "Organ Prolapse Emergency")
]

EMERGENCY_DIRECTORY = {
    "hotlines": [
        {"name": "ASPCA Animal Poison Control Center (24/7)", "phone": "(888) 426-4435", "note": "Immediate toxicology consultation for ingested foods, plants, or meds"},
        {"name": "Pet Poison Helpline (24/7)", "phone": "(855) 764-7661", "note": "24-hour veterinary toxicology support"},
        {"name": "Local Veterinary Emergency Triage", "phone": "Search nearest 24-hr ER", "note": "Call ahead while en route so the team prepares oxygen & triage"}
    ],
    "regional_hospitals": [
        {"region": "General / Nearest 24-Hour ER", "name": "24/7 Emergency & Critical Care Animal Hospital", "phone": "Use Maps / Call Local ER", "hours": "Open 24 Hours", "services": "Oxygen therapy, IV fluids, emergency surgery, avian/exotic stabilization"},
        {"region": "New York / Northeast", "name": "Schwarzman Animal Medical Center (AMC)", "phone": "(212) 838-8100", "hours": "24/7 Emergency", "services": "Full specialty & exotic ER"},
        {"region": "California / West Coast", "name": "UC Davis Veterinary Medical Teaching Hospital ER", "phone": "(530) 752-1393", "hours": "24/7 Emergency", "services": "Small animal, avian & exotic critical care"},
        {"region": "Texas / South", "name": "Texas A&M Small Animal Teaching Hospital ER", "phone": "(979) 845-2351", "hours": "24/7 Emergency", "services": "24-hour ICU & zoological/exotic medicine"},
        {"region": "UK / London", "name": "Royal Veterinary College Queen Mother Hospital", "phone": "+44 1707 666399", "hours": "24/7 Emergency", "services": "Emergency & critical care referral"},
        {"region": "India / Bengaluru & Mumbai", "name": "Cessna Lifeline / Crown Vet 24x7 Emergency", "phone": "+91 80 4110 2020", "hours": "24/7 Emergency", "services": "Emergency stabilization, diagnostics & surgery"}
    ]
}

VET_KNOWLEDGE_ARTICLES = [
    {
        "id": "kb_triage_general",
        "species": ["all"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "AAHA / WSAVA Acute Symptom Triage Consensus",
        "topics": ["vomit", "diarrhea", "lethargy", "appetite", "fever", "triage", "sick", "pain", "cough"],
        "summary": "Vomiting or diarrhea lasting >24 hours, blood in stool/vomit, repeated unproductive retching, severe lethargy, or refusal of water warrants prompt veterinary evaluation. Mild single-episode stomach upset in bright, hydrated adult dogs/cats may be monitored briefly if no toxins or foreign bodies are suspected."
    },
    {
        "id": "kb_dog_nutrition",
        "species": ["dog"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "WSAVA Global Nutrition Guidelines for Dogs",
        "topics": ["food", "diet", "portion", "weight", "calories", "chocolate", "grape", "onion", "eat"],
        "summary": "Calculate resting energy requirement (RER = 70 × weight_kg^0.75) multiplied by life-stage factor (1.6–1.8 neutered adult, 2.0–3.0 puppy, 1.0–1.2 weight loss). Strictly avoid chocolate, grapes/raisins, xylitol, onions, garlic, macadamia nuts, and cooked bones."
    },
    {
        "id": "kb_cat_urinary",
        "species": ["cat"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "AAFP Feline Lower Urinary Tract & Hydration Consensus",
        "topics": ["litter", "pee", "urine", "urinate", "straining", "crystal", "water", "kidney"],
        "summary": "Cats—especially males—straining in the litter box with little or no urine output may have a life-threatening urethral blockage requiring emergency care within hours. Increasing wet food intake and water fountains supports kidney and urinary health."
    },
    {
        "id": "kb_cat_toxins",
        "species": ["cat"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "ASPCA Feline Toxicology Protocol",
        "topics": ["lily", "lilies", "plant", "garlic", "onion", "flea", "permethrin", "toxin"],
        "summary": "True lilies (Lilium/Hemerocallis species) cause rapid, fatal kidney failure in cats even from pollen on fur. Never apply dog permethrin flea products to cats—they cause severe tremors and seizures."
    },
    {
        "id": "kb_rabbit_gi",
        "species": ["rabbit"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "House Rabbit Society & Exotic Vet GI Stasis Protocol",
        "topics": ["poop", "pellet", "hay", "stasis", "eat", "hunched", "teeth", "grind", "gas"],
        "summary": "Rabbits rely on continuous fiber fermentation from 80%+ grass hay. If a rabbit stops eating or stops producing fecal pellets for 8–12 hours, or sits hunched grinding teeth loudly, treat as GI Stasis—seek an exotic vet SOON/NOW."
    },
    {
        "id": "kb_bird_air",
        "species": ["bird"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "AAV Avian Respiratory & Husbandry Guidelines",
        "topics": ["breath", "tail bob", "feather", "pluck", "teflon", "beak", "sleep", "fluffed", "bottom of cage"],
        "summary": "Birds hide illness instinctively. Sitting fluffed at the bottom of the cage, tail-bobbing with each breath, or open-beak breathing indicates severe distress (NOW emergency). Eliminate PTFE/Teflon fumes, scented candles, and aerosols."
    },
    {
        "id": "kb_reptile_husbandry",
        "species": ["reptile"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "ARAV Reptile Husbandry & MBD Prevention Guide",
        "topics": ["uvb", "calcium", "shed", "temp", "bask", "eat", "soft jaw", "shell", "impaction"],
        "summary": "Over 70% of captive reptile illnesses stem from improper thermal gradients, missing linear UVB bulbs (replaced every 6–12 months), or inadequate calcium/D3 supplementation leading to Metabolic Bone Disease."
    },
    {
        "id": "kb_fish_water",
        "species": ["fish"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "WAVMA Aquatic Water Quality & Fish Triage Guide",
        "topics": ["fin", "spot", "ich", "water", "ammonia", "nitrite", "swim", "float", "gasp", "tank"],
        "summary": "Test Ammonia (target 0 ppm), Nitrite (0 ppm), Nitrate (<20 ppm), pH, and temperature immediately before medicating. White salt-like spots suggest Ich; frayed/cloudy edges suggest fin rot often triggered by ammonia or stress."
    },
    {
        "id": "kb_small_mammal",
        "species": ["small_mammal"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "AEMV Small Mammal Clinical Care Reference",
        "topics": ["vitamin c", "wet tail", "wheel", "sneeze", "wheeze", "bedding", "teeth", "lump", "lethargy"],
        "summary": "Guinea pigs require daily Vitamin C (25–50 mg/day) to prevent scurvy. Hamsters with watery diarrhea ('wet tail') need urgent antibiotics. Rats and guinea pigs with clicking/wheezing breathing often have bacterial URIs exacerbated by dusty pine/cedar bedding."
    },
    {
        "id": "kb_post_visit",
        "species": ["all"],
        "source_type": "Clinic Policy",
        "source_title": "Furry Friend Post-Procedure & Vaccination Recovery Policy",
        "topics": ["vaccine", "vaccination", "spay", "neuter", "surgery", "stitches", "incision", "cone", "sleepy", "sore"],
        "summary": "Mild tiredness, reduced appetite, or localized soreness for 24–48 hours after vaccines is common. Keep e-collars (cones) on after surgery; inspect incisions twice daily for redness, swelling, gaping, or discharge. Facial hives, swelling, or repeated vomiting after a vaccine require immediate vet contact."
    },
    {
        "id": "kb_photo_check",
        "species": ["all"],
        "source_type": "General Care Guide",
        "source_title": "Visual Observation & Photo Pre-Screen Guide",
        "topics": ["skin", "rash", "coat", "eye", "ear", "paw", "teeth", "stool", "photo", "image"],
        "summary": "Photo checks provide preliminary visual observations (redness, symmetry, discharge, tartar, stool consistency) and cannot replace physical exams, cytology, or lab tests. Always capture bright, in-focus close-ups plus a wider context shot."
    },
    {
        "id": "kb_trauma_injury",
        "species": ["all"],
        "source_type": "Vet-Reviewed Article",
        "source_title": "Emergency Fracture, Limb Injury & Pain Triage Guide",
        "topics": ["broken", "leg", "fracture", "limp", "sprain", "paw", "wing", "wound", "cut", "bleed", "swollen", "hurt", "injury", "fall", "pain"],
        "summary": "Suspected fractures, broken legs, non-weight-bearing limping, or deep wounds require immediate immobilization and 24-hour ER vet evaluation. Support the pet gently on a towel/board, keep warm, never attempt home splinting or give human painkillers (ibuprofen/acetaminophen)."
    }
]

VACCINE_PARASITE_TEMPLATES = {
    "dog": [
        {"name": "Rabies", "category": "Core Vaccine", "schedule": "12–16 weeks, booster at 1 yr, then every 1–3 yrs per local law", "lifestyle": "All dogs"},
        {"name": "DHPP (Distemper, Hepatitis, Parvo, Parainfluenza)", "category": "Core Vaccine", "schedule": "6–8, 10–12, 14–16 weeks; 1 yr booster, then every 3 yrs", "lifestyle": "All dogs"},
        {"name": "Bordetella (Kennel Cough)", "category": "Lifestyle Vaccine", "schedule": "Every 6–12 months", "lifestyle": "Daycare, boarding, dog parks, grooming"},
        {"name": "Leptospirosis", "category": "Lifestyle Vaccine", "schedule": "Initial 2-dose series, then annual", "lifestyle": "Outdoor access, puddles, wildlife areas"},
        {"name": "Heartworm & Flea/Tick Prevention", "category": "Parasite Control", "schedule": "Monthly year-round (or 6/12-mo injectable)", "lifestyle": "All dogs"}
    ],
    "cat": [
        {"name": "FVRCP (Panleukopenia, Rhinotracheitis, Calicivirus)", "category": "Core Vaccine", "schedule": "8, 12, 16 weeks; 1 yr booster, then every 3 yrs", "lifestyle": "All cats (indoor & outdoor)"},
        {"name": "Rabies", "category": "Core Vaccine", "schedule": "12–16 weeks, booster at 1 yr, then 1–3 yrs", "lifestyle": "All cats"},
        {"name": "FeLV (Feline Leukemia)", "category": "Core for Kittens / Lifestyle", "schedule": "2-dose kitten series + 1 yr booster; annual if outdoor/multi-cat", "lifestyle": "Kittens & outdoor/social cats"},
        {"name": "Broad-Spectrum Flea, Heartworm & Dewormer", "category": "Parasite Control", "schedule": "Monthly topical or oral", "lifestyle": "All cats (indoor cats still face mosquito/flea entry)"}
    ],
    "rabbit": [
        {"name": "RHDV2 (Rabbit Hemorrhagic Disease Virus 2)", "category": "Core Vaccine", "schedule": "Initial dose at 10+ weeks, annual booster (region dependent)", "lifestyle": "All domestic rabbits"},
        {"name": "Myxomatosis (UK/EU regions)", "category": "Regional Core", "schedule": "Annual", "lifestyle": "UK/Europe & outdoor exposure"},
        {"name": "Rabbit-Safe Flea & Ear Mite Check", "category": "Parasite Control", "schedule": "Vet-prescribed selamectin/imidacloprid ONLY (NEVER fipronil/Frontline!)", "lifestyle": "All rabbits"}
    ],
    "bird": [
        {"name": "Annual Exotic Avian Wellness & Fecal Gram Stain", "category": "Preventive Check", "schedule": "Every 12 months", "lifestyle": "All companion birds"},
        {"name": "Polyomavirus / Psittacosis Screening", "category": "Lifestyle / Flock Health", "schedule": "New bird quarantine (30–45 days) & multi-bird homes", "lifestyle": "New arrivals & aviaries"}
    ],
    "reptile": [
        {"name": "Annual Fecal Parasite Float & Cryptosporidium Screen", "category": "Preventive Check", "schedule": "Every 6–12 months & new additions", "lifestyle": "All reptiles"},
        {"name": "UVB Bulb Output Replacement", "category": "Husbandry Preventive", "schedule": "Every 6–12 months (even if bulb still lights up!)", "lifestyle": "Diurnal lizards & turtles"}
    ],
    "fish": [
        {"name": "30-Day Quarantine Tank Protocol", "category": "Disease Prevention", "schedule": "Before introducing any new fish or live plants", "lifestyle": "All aquariums"},
        {"name": "Weekly Water Chemistry Log (NH3, NO2, NO3, pH)", "category": "Preventive Care", "schedule": "Weekly & whenever behavior changes", "lifestyle": "All freshwater/marine tanks"}
    ],
    "small_mammal": [
        {"name": "Canine Distemper & Rabies (Ferrets ONLY)", "category": "Core Vaccine (Ferret)", "schedule": "8, 11, 14 weeks; annual boosters", "lifestyle": "Ferrets"},
        {"name": "Dental & Mite / Parasite Wellness Exam", "category": "Preventive Check", "schedule": "Every 6–12 months", "lifestyle": "Guinea pigs, chinchillas, hamsters, rats, hedgehogs"}
    ]
}

TRAINING_PLANS = [
    {
        "id": "recall",
        "title": "Reliable Recall ('Come')",
        "species": ["dog", "cat", "rabbit", "bird"],
        "goal": "Build an enthusiastic, instant response when called even around mild distractions.",
        "steps": [
            "Pair the cue word ('Come!' or clicker/whistle) with high-value micro-treats at 1–2 meters indoors with zero distractions.",
            "Never call your pet to scold, trim nails, or end fun abruptly—reward generously every single time they arrive.",
            "Practice restrained recall / hallway ping-pong between two family members to build speed and excitement.",
            "Add a 5–10m long line outdoors (or safe enclosed room for cats/rabbits/birds) before testing off-leash reliability.",
            "Proof gradually around low, medium, then higher distractions using jackpot rewards."
        ]
    },
    {
        "id": "leash_manners",
        "title": "Loose-Leash Walking & Harness Comfort",
        "species": ["dog", "cat", "rabbit", "small_mammal"],
        "goal": "Walk calmly without pulling, lunging, or harness panic.",
        "steps": [
            "Desensitize the harness indoors: reward sniffing, slipping head/paws through, and wearing for 60 seconds with treats.",
            "Mark and reward right beside your thigh ('check-in zone') every 2–3 steps indoors before stepping outside.",
            "Use the 'Red Light / Green Light' rule: if tension appears on the leash, gently stop and wait; move forward only when slack returns.",
            "Incorporate decompression sniff breaks on cue ('Go sniff!') so walks stay rewarding mentally."
        ]
    },
    {
        "id": "litter_training",
        "title": "Litter Box Mastery",
        "species": ["cat", "rabbit", "small_mammal"],
        "goal": "Consistent, stress-free litter box habits.",
        "steps": [
            "Use the N+1 rule for cats (1 box per cat plus 1 extra) in quiet, accessible locations away from loud appliances.",
            "For rabbits/ferrets, place a low-entry litter box directly in their preferred cage corner and hang hay above/inside the front edge.",
            "Use unscented, dust-free litter (paper pellets/aspen for rabbits & small mammals—never clumping clay for rabbits).",
            "Clean accidents with enzymatic cleaner (never ammonia) and place droppings back into the box to anchor scent."
        ]
    },
    {
        "id": "crate_training",
        "title": "Calm Crate / Carrier Sanctuary",
        "species": ["dog", "cat", "rabbit", "bird", "small_mammal"],
        "goal": "Make carriers and crates a safe den for rest, travel, and vet visits.",
        "steps": [
            "Leave the clean carrier open in a common room lined with a familiar-smelling blanket and hidden treats.",
            "Feed meals just inside the doorway, gradually moving bowls toward the back over 5–7 days.",
            "Close the door gently for 10–30 seconds while offering a lick mat or favorite chew, opening before any whining starts.",
            "Practice calm 2-minute car rides ending with praise or a pleasant destination so carrier ≠ only vet."
        ]
    },
    {
        "id": "socialization",
        "title": "Confidence & Positive Socialization",
        "species": ["dog", "cat", "rabbit", "bird", "small_mammal"],
        "goal": "Build calm curiosity around new people, sounds, surfaces, and handling.",
        "steps": [
            "Keep exposures below your pet's stress threshold: observe at a comfortable distance while pairing with high-value food.",
            "Practice gentle 'cooperative care' handling (touching paws, looking in ears, lifting lips, weighing on a scale) paired with treats.",
            "Play low-volume sound desensitization clips (doorbells, thunder, clippers) during play or mealtime.",
            "End every session on a calm win—never force interaction if your pet freezes, hides, flattens ears, or lunges."
        ]
    }
]

POST_VISIT_PROTOCOLS = [
    {
        "id": "spay_neuter",
        "title": "Spay / Neuter & Soft-Tissue Surgery Recovery",
        "timeline": "Days 1–14",
        "do": [
            "Keep the recovery cone (e-collar) or surgical recovery suit on 24/7 unless directly supervised.",
            "Restrict running, jumping on furniture, stairs, and rough play for 10–14 days.",
            "Check the incision twice daily: edges should stay closed, clean, and dry.",
            "Give prescribed pain meds exactly on schedule with a small meal if directed."
        ],
        "watch_for": "Redness spreading >1 cm, yellow/green pus, foul odor, open stitches, persistent vomiting, or refusal to eat >24 hrs."
    },
    {
        "id": "vaccination_reaction",
        "title": "Post-Vaccination Care (24–48 Hours)",
        "timeline": "Hours 0–48",
        "do": [
            "Offer a quiet resting spot, fresh water, and normal meals.",
            "Mild sleepiness, slight drop in appetite, or tender injection site for 1–2 days is expected.",
            "Use a cool damp cloth gently if mild localized warmth occurs (never give human ibuprofen/acetaminophen)."
        ],
        "watch_for": "Facial swelling, hives/bumps, repeated vomiting/diarrhea, severe lethargy, or difficulty breathing—seek immediate ER care."
    },
    {
        "id": "dental_procedure",
        "title": "Post-Dental Cleaning & Extractions",
        "timeline": "Days 1–7",
        "do": [
            "Offer softened/wet food or soaked kibble for 5–7 days if extractions were performed.",
            "Avoid hard chews, sticks, and tug toys until your vet clears oral healing.",
            "Give any prescribed antibiotics or anti-inflammatories completely as directed."
        ],
        "watch_for": "Ongoing bright red mouth bleeding, pawing frantically at the jaw, foul smell, or refusal to eat."
    }
]


def detect_red_flags(text: str) -> list[dict]:
    """Detect urgent veterinary emergency phrases and toxin ingestion events in user text."""
    import re as _re
    lowered = (text or "").lower()
    matches = []
    seen_labels = set()
    for phrase, category in RED_FLAG_KEYWORDS:
        if phrase in lowered and category not in seen_labels:
            seen_labels.add(category)
            matches.append({"phrase": phrase, "category": category})

    # Catch modified toxin ingestion phrasing (e.g. "ate dark chocolate", "swallowed 3 grapes")
    ingestion_rules = [
        (r"\b(?:ate|eaten|swallowed|ingested|chewed|licked|got into)\b.{0,28}\b(?:chocolate|cocoa|brownie)\b", "ate chocolate", "Chocolate Toxicity"),
        (r"\b(?:ate|eaten|swallowed|ingested|chewed|got into)\b.{0,28}\b(?:grapes?|raisins?|currants?)\b", "ate grapes/raisins", "Grape/Raisin Toxicity (Renal Failure Risk)"),
        (r"\b(?:ate|eaten|swallowed|ingested|chewed|licked|got into)\b.{0,28}\b(?:sugar[- ]?free gum|birch sugar|mint)\b", "ingested xylitol", "Xylitol Hypoglycemia / Liver Toxicity"),
        (r"\b(?:ate|eaten|swallowed|ingested|chewed|licked|got into)\b.{0,28}\b(?:sago palm|onion|garlic|macadamia)\b", "ingested toxin", "Suspected Toxicity / Poisoning"),
    ]
    for pattern, label_phrase, category in ingestion_rules:
        if category not in seen_labels and _re.search(pattern, lowered):
            seen_labels.add(category)
            matches.append({"phrase": label_phrase, "category": category})
    return matches


def compute_nutrition_guidance(species: str, weight_kg: float, age_stage: str, activity: str, conditions: str = "", allergies: str = "") -> dict:
    """Calculate evidence-based daily energy & portion guidance per species."""
    w = max(0.05, float(weight_kg or 1.0))
    act = (activity or "moderate").lower()
    stage = (age_stage or "adult").lower()
    cond_l = (conditions or "").lower()

    if species == "dog":
        rer = 70.0 * (w ** 0.75)
        factor = 1.6
        if stage == "juvenile":
            factor = 2.4
        elif stage == "senior":
            factor = 1.35
        elif "high" in act:
            factor = 2.0
        elif "low" in act:
            factor = 1.3
        if "obese" in cond_l or "overweight" in cond_l:
            factor = 1.05
        kcal = round(rer * factor)
        meals = "3–4 small meals/day" if stage == "juvenile" else "2 measured meals/day"
        toxic = "Chocolate, grapes/raisins, xylitol, onions, garlic, macadamia nuts, alcohol, cooked bones."
        summary = f"Estimated ~{kcal} kcal/day (RER {round(rer)} kcal × {factor}). Feed {meals} using complete AAFCO/FEDIAF-balanced dog food."
    elif species == "cat":
        rer = 70.0 * (w ** 0.75)
        factor = 1.2
        if stage == "juvenile":
            factor = 2.5
        elif "high" in act:
            factor = 1.4
        elif "low" in act or "obese" in cond_l:
            factor = 0.95
        kcal = round(rer * factor)
        meals = "3–4 small meals/day" if stage == "juvenile" else "2–3 measured meals/day (include wet food for hydration)"
        toxic = "Lilies (all parts), onions, garlic, grapes, chocolate, raw dough, essential oils."
        summary = f"Estimated ~{kcal} kcal/day (RER {round(rer)} kcal × {factor}). Feed {meals}; obligate carnivore requiring taurine-rich animal protein."
    elif species == "rabbit":
        kcal = round(100 * (w ** 0.75))
        pellets_tbsp = max(1, round(w * 1.5))
        greens_cups = max(1, round(w * 1.0, 1))
        toxic = "Iceberg lettuce, avocado, chocolate, potato, onion, sugary human treats, yogurt drops."
        summary = f"Unlimited grass hay (80%+ of diet—Timothy/Orchard; Alfalfa only if <6 months), ~{pellets_tbsp} tbsp plain timothy pellets/day, and ~{greens_cups} cup(s) dark leafy greens/day."
    elif species == "bird":
        kcal = round(110 * (w ** 0.75))
        toxic = "Avocado (fatal), chocolate, caffeine, alcohol, onion, garlic, fruit pits/apple seeds, high-salt foods."
        summary = f"Target 65–75% formulated avian pellets, 20–25% fresh chopped veggies/leafy greens, and <=10% seeds/fruit as training treats (approx. {kcal} kcal/day)."
    elif species == "reptile":
        kcal = round(32 * (w ** 0.75))
        toxic = "Fireflies (fatal!), wild-caught insects (pesticides/parasites), avocado, iceberg lettuce, rhubarb."
        summary = "Species-specific insectivore/herbivore/carnivore schedule. Dust feeder insects with calcium (without D3 daily/alternating; with D3 per UVB setup) and gut-load 24h before feeding."
    elif species == "fish":
        kcal = 0
        toxic = "Overfeeding (causes ammonia spikes!), soap residue, un-dechlorinated tap water."
        summary = "Feed only what fish consume completely within 60–90 seconds once or twice daily (1 fast day/week helps prevent bloat in bettas/goldfish). Match sinking vs floating pellets to species."
    else:  # small_mammal
        kcal = round(90 * (w ** 0.75))
        toxic = "Chocolate, onion, garlic, raw kidney beans, citrus (for male rats), sugary yogurt drops, iceberg lettuce."
        summary = "Species-specific base (e.g., unlimited timothy hay + 25–50mg Vitamin C daily for guinea pigs; high-meat/fat carnivore diet for ferrets; lab blocks + safe seeds/veggies for hamsters/rats)."

    cautions = []
    if allergies:
        cautions.append(f"Avoid documented allergens: {allergies}.")
    if "kidney" in cond_l or "renal" in cond_l:
        cautions.append("Consider vet-prescribed renal diet (controlled phosphorus & high hydration).")
    if "diabet" in cond_l:
        cautions.append("Maintain strict meal timing synchronized with insulin; avoid simple sugars/high-glycemic treats.")
    if "allerg" in cond_l or "ibd" in cond_l or "sensitiv" in cond_l:
        cautions.append("Consider hydrolyzed or single novel-protein diet trial under vet guidance.")

    return {
        "estimated_kcal": kcal,
        "summary": summary,
        "avoid_toxins": toxic,
        "condition_notes": cautions
    }


def retrieve_relevant_articles(species: str, query_text: str, limit: int = 3) -> list[dict]:
    """Retrieve matching vet-reviewed knowledge base articles for RAG & source citations."""
    q = (query_text or "").lower()
    scored = []
    for art in VET_KNOWLEDGE_ARTICLES:
        if species not in art["species"] and "all" not in art["species"]:
            continue
        score = 1 if species in art["species"] else 0
        for topic in art["topics"]:
            if topic in q:
                score += 3
        scored.append((score, art))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [item[1] for item in scored[:limit]]


TOXIC_SUBSTANCES = [
    {
        "id": "tox_chocolate",
        "name": "Chocolate & Cocoa (Theobromine / Caffeine)",
        "aliases": ["chocolate", "cocoa", "dark chocolate", "baking chocolate", "brownie", "cacao"],
        "species": ["dog", "cat", "bird", "rabbit", "small_mammal"],
        "severity": "CRITICAL",
        "mechanism": "Theobromine and caffeine stimulate the heart and central nervous system; baking and dark chocolate contain 5–10× more theobromine than milk chocolate.",
        "symptoms": "Vomiting, diarrhea, extreme restlessness, panting, racing heart rate, tremors, seizures.",
        "immediate_action": "Note the type (milk vs. dark vs. baking), approximate grams/ounces eaten, and your pet's weight, then call a 24h ER vet or ASPCA Poison Control immediately.",
        "do_not": "Do NOT wait for tremors or seizures before calling; do NOT induce vomiting unless a vet specifically instructs you.",
        "source": "ASPCA Animal Poison Control & Merck Veterinary Manual",
    },
    {
        "id": "tox_xylitol",
        "name": "Xylitol (Birch Sugar / Artificial Sweetener)",
        "aliases": ["xylitol", "birch sugar", "sugar free gum", "gum", "sugar-free peanut butter", "mint", "toothpaste"],
        "species": ["dog", "small_mammal"],
        "severity": "CRITICAL",
        "mechanism": "Triggers a massive, rapid insulin surge in dogs within 15–30 minutes, causing life-threatening hypoglycemia and potential acute liver necrosis.",
        "symptoms": "Sudden weakness, staggering, collapse, vomiting, tremors, seizures.",
        "immediate_action": "Emergency NOW — rush to a 24-hour ER clinic immediately and bring the product packaging.",
        "do_not": "Do NOT wait to see if symptoms appear; blood sugar can crash within 30 minutes.",
        "source": "FDA Center for Veterinary Medicine & Pet Poison Helpline",
    },
    {
        "id": "tox_grapes",
        "name": "Grapes, Raisins, Currants & Sultanas",
        "aliases": ["grape", "grapes", "raisin", "raisins", "currant", "sultana", "fruitcake"],
        "species": ["dog", "cat"],
        "severity": "CRITICAL",
        "mechanism": "Tartaric acid toxicity causes unpredictable, potentially fatal acute kidney injury even from small quantities.",
        "symptoms": "Vomiting within hours, lethargy, appetite loss, abdominal pain, decreased or absent urination.",
        "immediate_action": "Contact an emergency vet immediately for prompt decontamination and IV kidney-protective fluids.",
        "do_not": "Do NOT assume a large dog is safe after eating only a few grapes—sensitivity varies widely.",
        "source": "ASPCA Animal Poison Control / JAVMA Tartaric Acid Studies",
    },
    {
        "id": "tox_lilies",
        "name": "True Lilies & Daylilies (Lilium / Hemerocallis)",
        "aliases": ["lily", "lilies", "easter lily", "stargazer", "tiger lily", "daylily", "asiatic lily", "pollen", "flower"],
        "species": ["cat"],
        "severity": "CRITICAL",
        "mechanism": "All parts of the plant—including petals, leaves, pollen licked off fur, and vase water—cause rapid, fatal acute renal failure in cats.",
        "symptoms": "Early vomiting or drooling (within 2 hours), followed by lethargy, dehydration, and kidney shutdown within 24–72 hours.",
        "immediate_action": "Rush your cat to a 24h veterinary ER immediately for decontamination and 48-hour IV fluid therapy. Wipe any pollen off coat with a damp cloth.",
        "do_not": "Do NOT wait for lethargy or kidney signs; early IV fluids within hours are critical for survival.",
        "source": "ASPCA Feline Toxicology Protocol & FDA",
    },
    {
        "id": "tox_allium",
        "name": "Onions, Garlic, Chives & Leeks (Allium species)",
        "aliases": ["onion", "garlic", "chives", "leek", "shallot", "scallion", "garlic powder", "onion soup"],
        "species": ["dog", "cat", "bird", "rabbit", "small_mammal"],
        "severity": "HIGH",
        "mechanism": "Organosulfoxides damage red blood cell membranes (Heinz body hemolytic anemia). Cats are especially sensitive; dried/powdered forms are highly concentrated.",
        "symptoms": "Vomiting, diarrhea, pale or yellow gums, weakness, rapid breathing, dark/reddish urine (may be delayed 1–5 days).",
        "immediate_action": "Call your vet or poison helpline with estimated amount and form (raw, cooked, or powder).",
        "do_not": "Do NOT ignore small repeated exposures or onion/garlic powder in human leftovers.",
        "source": "Merck Veterinary Manual — Allium Toxicosis",
    },
    {
        "id": "tox_human_painkillers",
        "name": "Human Painkillers (Ibuprofen, Naproxen, Acetaminophen)",
        "aliases": ["ibuprofen", "advil", "motrin", "naproxen", "aleve", "acetaminophen", "tylenol", "paracetamol", "aspirin", "nsaid"],
        "species": ["dog", "cat", "bird", "small_mammal"],
        "severity": "CRITICAL",
        "mechanism": "NSAIDs cause severe stomach ulcers and acute kidney failure; acetaminophen (Tylenol/paracetamol) causes fatal methemoglobinemia and liver failure, especially in cats.",
        "symptoms": "Vomiting (possibly bloody), dark tarry stool, brown/blue gums (cats), facial swelling, severe lethargy.",
        "immediate_action": "Immediate ER vet or poison control call with exact milligram strength and pill count.",
        "do_not": "NEVER give human OTC pain relievers to pets without explicit veterinary dosing.",
        "source": "ASPCA & Pet Poison Helpline Toxicology Reference",
    },
    {
        "id": "tox_avocado",
        "name": "Avocado (Persin)",
        "aliases": ["avocado", "guacamole", "avocado pit", "persin"],
        "species": ["bird", "rabbit", "small_mammal", "dog", "cat"],
        "severity": "CRITICAL",
        "mechanism": "Persin causes rapid, often fatal myocardial necrosis and respiratory fluid buildup in birds, rabbits, and guinea pigs; pits also cause GI obstruction in dogs.",
        "symptoms": "Birds/rabbits: sudden weakness, fluffed feathers, open-mouth breathing, collapse. Dogs: vomiting or obstruction signs.",
        "immediate_action": "For birds, rabbits, or small mammals, seek emergency avian/exotic veterinary care immediately.",
        "do_not": "Do NOT feed any part of avocado (flesh, skin, pit, leaves) to birds or pocket pets.",
        "source": "AAV Avian Medicine & Merck Veterinary Manual",
    },
    {
        "id": "tox_ptfe",
        "name": "Non-Stick Cookware Fumes (PTFE / Teflon) & Aerosols",
        "aliases": ["teflon", "ptfe", "nonstick", "non-stick", "cookware", "fumes", "smoke", "air freshener", "candle", "essential oil"],
        "species": ["bird", "cat", "small_mammal"],
        "severity": "CRITICAL",
        "mechanism": "Overheated PTFE cookware releases colorless, odorless gases that cause acute fatal pulmonary hemorrhage in birds within minutes; essential oil diffusers irritate cat airways/liver.",
        "symptoms": "Tail bobbing, open-mouth gasping, acute distress, sudden collapse in birds; drooling/wheezing in cats.",
        "immediate_action": "Move the bird or pet to fresh outdoor/well-ventilated air immediately and call an avian/emergency vet en route.",
        "do_not": "Do NOT keep birds near the kitchen or use self-cleaning oven cycles with birds indoors.",
        "source": "Association of Avian Veterinarians (AAV) Safety Advisory",
    },
    {
        "id": "tox_antifreeze",
        "name": "Antifreeze (Ethylene Glycol)",
        "aliases": ["antifreeze", "ethylene glycol", "coolant", "windshield fluid", "brake fluid"],
        "species": ["dog", "cat"],
        "severity": "CRITICAL",
        "mechanism": "Sweet-tasting liquid rapidly metabolizes into calcium oxalate crystals that destroy kidney tubules within hours.",
        "symptoms": "Early 'drunk' staggering, vomiting, excessive thirst (0–12h), followed by deceptive improvement and fatal kidney failure (12–72h).",
        "immediate_action": "Emergency NOW — antidote (fomepizole/ethanol) only works effectively if given within the first few hours.",
        "do_not": "Do NOT wait even if the pet seems to recover after initial staggering.",
        "source": "ASPCA Animal Poison Control",
    },
    {
        "id": "tox_rodenticide",
        "name": "Rat & Mouse Poison (Rodenticides)",
        "aliases": ["rat poison", "mouse poison", "rodenticide", "d-con", "bromethalin", "bait", "cholecalciferol"],
        "species": ["dog", "cat", "bird", "small_mammal"],
        "severity": "CRITICAL",
        "mechanism": "Different baits cause fatal internal bleeding (anticoagulants), brain swelling (bromethalin), or severe hypercalcemia/kidney failure (cholecalciferol).",
        "symptoms": "Weakness, pale gums, bruising, coughing blood, tremors, seizures (often delayed 1–5 days).",
        "immediate_action": "Bring the exact bait box/ingredient label to a 24h vet ER immediately—treatment depends completely on the active chemical.",
        "do_not": "Do NOT assume your pet is fine because they feel normal right after eating bait.",
        "source": "Pet Poison Helpline Rodenticide Triage",
    },
    {
        "id": "tox_macadamia",
        "name": "Macadamia Nuts",
        "aliases": ["macadamia", "macadamia nut", "white chocolate cookie"],
        "species": ["dog"],
        "severity": "HIGH",
        "mechanism": "Unknown toxin causes transient hind-limb weakness, muscle tremors, and elevated body temperature within 12 hours.",
        "symptoms": "Wobbly back legs, inability to stand, tremors, vomiting, fever.",
        "immediate_action": "Call your veterinarian or poison helpline, especially if baked with chocolate or raisins.",
        "do_not": "Do NOT overlook cookies containing both macadamia nuts and chocolate/xylitol.",
        "source": "ASPCA Animal Poison Control",
    },
    {
        "id": "tox_sago_palm",
        "name": "Sago Palm (Cycas revoluta)",
        "aliases": ["sago palm", "cycad", "palm seed", "fern palm"],
        "species": ["dog", "cat"],
        "severity": "CRITICAL",
        "mechanism": "Cycasin in seeds, fronds, and roots causes acute fulminant liver failure and severe coagulopathy; seeds are especially lethal.",
        "symptoms": "Profuse vomiting, bloody diarrhea, yellowing gums/eyes (jaundice), seizures.",
        "immediate_action": "Immediate 24h emergency veterinary care for aggressive decontamination and liver support.",
        "do_not": "Do NOT delay care—mortality rate exceeds 50% without rapid ER treatment.",
        "source": "ASPCA Toxic & Non-Toxic Plants Database",
    },
    {
        "id": "tox_fireflies",
        "name": "Fireflies / Lightning Bugs & Wild Pesticide Insects",
        "aliases": ["firefly", "fireflies", "lightning bug", "wild bug", "pesticide insect"],
        "species": ["reptile", "bird"],
        "severity": "CRITICAL",
        "mechanism": "Fireflies contain lucibufagins (cardiac toxins similar to toad venom) that are rapidly fatal even from a single insect in bearded dragons and lizards.",
        "symptoms": "Darkened beard, gaping mouth, severe lethargy, sudden collapse within hours.",
        "immediate_action": "Contact an exotic/reptile emergency vet immediately for activated charcoal / supportive care.",
        "do_not": "NEVER feed wild-caught insects to pet reptiles.",
        "source": "Association of Reptile and Amphibian Veterinarians (ARAV)",
    },
    {
        "id": "tox_water_toxins",
        "name": "Chlorine, Ammonia & Household Soap in Aquariums",
        "aliases": ["ammonia", "chlorine", "chloramine", "tap water", "soap", "bleach", "nitrite"],
        "species": ["fish"],
        "severity": "CRITICAL",
        "mechanism": "Un-dechlorinated tap water and ammonia spikes burn delicate gill lamellae and block oxygen transfer.",
        "symptoms": "Gasping at surface, red/inflamed gills, erratic darting, clamping fins, bottom-sitting.",
        "immediate_action": "Perform an immediate partial water change using temperature-matched, dechlorinated water (e.g., Seachem Prime) and test ammonia/nitrite.",
        "do_not": "NEVER wash aquarium decor or filters with dish soap or household detergents.",
        "source": "WSAVA / Aquatic Veterinary Water Quality Guidelines",
    },
]

