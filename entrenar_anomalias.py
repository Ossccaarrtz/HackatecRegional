import pandas as pd
from sklearn.ensemble import IsolationForest
import joblib

# --------------------------
# 1. Cargar dataset de sensores
# --------------------------
df = pd.read_csv("datosSensores.csv", sep=";")   # si tu CSV usa punto y coma
print("✅ Datos cargados:", df.shape)

# --------------------------
# 2. Seleccionar columnas de sensores
# --------------------------
features = ["temperatura", "humedad", "ldr", "gasNivel"]

if not all(col in df.columns for col in features):
    raise ValueError(f"El CSV debe contener las columnas: {features}")

X = df[features].fillna(0)

# --------------------------
# 3. Entrenar Isolation Forest
# --------------------------
print("\n🤖 Entrenando modelo de Anomalías con Isolation Forest...")

iso = IsolationForest(
    n_estimators=300,     # más árboles por dataset grande
    contamination=0.02,   # ~2% de datos se considerarán anomalías
    random_state=42
)

iso.fit(X)

# --------------------------
# 4. Guardar modelo
# --------------------------
joblib.dump(iso, "modelo_anomalias.pkl")
print("💾 Modelo de anomalías guardado en modelo_anomalias.pkl")

# --------------------------
# 5. Verificación rápida
# --------------------------
preds = iso.predict(X[:20])  # prueba con 20 registros
print("\n🔎 Predicciones de prueba (1=Normal, -1=Anómalo):")
print(preds)

scores = iso.decision_function(X[:20])
print("\n📊 Scores de prueba:")
print(scores)
