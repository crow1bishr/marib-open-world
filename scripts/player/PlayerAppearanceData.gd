extends Resource

var preset_name_ar: String = "زي يمني تقليدي"
var skin_color: Color = Color(0.78, 0.58, 0.44)
var torso_color: Color = Color(0.92, 0.90, 0.85)
var sleeve_color: Color = Color(0.88, 0.86, 0.80)
var trouser_color: Color = Color(0.24, 0.28, 0.34)
var shoe_color: Color = Color(0.18, 0.14, 0.11)
var has_headwear: bool = true
var headwear_color: Color = Color(0.95, 0.92, 0.84)
var hair_color: Color = Color(0.12, 0.10, 0.09)

static func get_presets() -> Array[Dictionary]:
	return [
		{
			"name": "زي يمني تقليدي",
			"torso": Color(0.93, 0.90, 0.84),
			"sleeve": Color(0.90, 0.87, 0.80),
			"trouser": Color(0.28, 0.24, 0.20),
			"shoe": Color(0.22, 0.15, 0.10),
			"has_headwear": true,
			"headwear": Color(0.96, 0.93, 0.86),
		},
		{
			"name": "زي حضري عصري",
			"torso": Color(0.20, 0.42, 0.58),
			"sleeve": Color(0.18, 0.38, 0.54),
			"trouser": Color(0.18, 0.20, 0.24),
			"shoe": Color(0.15, 0.15, 0.16),
			"has_headwear": false,
			"headwear": Color(0.20, 0.22, 0.25),
		},
		{
			"name": "زي صحراوي عملي",
			"torso": Color(0.68, 0.56, 0.38),
			"sleeve": Color(0.64, 0.52, 0.35),
			"trouser": Color(0.32, 0.28, 0.22),
			"shoe": Color(0.20, 0.16, 0.12),
			"has_headwear": true,
			"headwear": Color(0.84, 0.72, 0.50),
		},
	]
