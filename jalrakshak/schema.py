FEATURES = (
    "ph", "Hardness", "Solids", "Chloramines", "Sulfate", "Conductivity",
    "Organic_carbon", "Trihalomethanes", "Turbidity",
)
PH_FEATURES = FEATURES[1:]
NULLABLE = {"ph", "Sulfate", "Trihalomethanes"}
LIMITATION = (
    "Screening prototype only. Confirm findings with appropriate laboratory testing. "
    "This tool cannot certify drinking water."
)
