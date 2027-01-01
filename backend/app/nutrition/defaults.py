from app.models.targets import Activity, Goal, Sex

RESTING_OFFSET = {Sex.MAN: 5, Sex.WOMAN: -161, Sex.UNSPECIFIED: -78}
ACTIVITY_FACTOR = {
    Activity.SEDENTARY: 1.2,
    Activity.LIGHT: 1.375,
    Activity.MODERATE: 1.55,
    Activity.ACTIVE: 1.725,
    Activity.VERY_ACTIVE: 1.9,
}
CALORIE_FACTOR = {Goal.CUT: 0.85, Goal.BULK: 1.10}
PROTEIN_G_PER_KG = {
    Goal.CUT: 1.8,
    Goal.BULK: 1.6,
    Goal.HIGH_PROTEIN: 1.6,
    Goal.MAINTAIN: 1.2,
    Goal.HIGH_FIBER: 1.2,
    Goal.LOWER_SODIUM: 1.2,
}
FIBER_G_PER_1000_KCAL = 14
LOWER_SODIUM_MG = 2300

CALORIE_FLOOR = {Sex.WOMAN: 1200, Sex.MAN: 1500, Sex.UNSPECIFIED: 1500}
LOWEST_CALORIE_FLOOR = min(CALORIE_FLOOR.values())
ADULT_AGE = 18
UNDERWEIGHT_BMI = 18.5

TYPICAL_KCAL = 2000
TYPICAL_WEIGHT_KG = 70

DISCLAIMER = "Estimates, not medical advice"
