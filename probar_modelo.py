import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
import joblib

# --------------------------
# 1. Cargar tus datos reales
# --------------------------
df = pd.read_csv("riesgos.csv")

# Convertir gasAlarma a 0/1 si está en True/False
if df["gasAlarma"].dtype != "int64" and df["gasAlarma"].dtype != "float64":
    df["gasAlarma"] = df["gasAlarma"].astype(int)

print("✅ Datos reales cargados:", df.shape)

# --------------------------
# 2. Generar datos sintéticos balanceados
# --------------------------
np.random.seed(42)
n = 500  # cantidad por clase

# Bajo riesgo
bajo = pd.DataFrame({
    "edad": np.random.randint(20, 60, n),
    "temperatura": np.random.normal(28, 3, n),
    "humedad": np.random.normal(45, 10, n),
    "ldr": np.random.randint(200, 800, n),
    "gasNivel": np.random.randint(20, 50, n),
    "nivelRiesgo": "Bajo"
})
bajo["gasAlarma"] = (bajo["gasNivel"] >= 90).astype(int)

# Moderado riesgo
moderado = pd.DataFrame({
    "edad": np.random.randint(20, 60, n),
    "temperatura": np.random.normal(36, 2, n),
    "humedad": np.random.normal(60, 10, n),
    "ldr": np.random.randint(200, 800, n),
    "gasNivel": np.random.randint(50, 90, n),
    "nivelRiesgo": "Moderado"
})
moderado["gasAlarma"] = (moderado["gasNivel"] >= 90).astype(int)

# Crítico riesgo
critico = pd.DataFrame({
    "edad": np.random.randint(20, 60, n),
    "temperatura": np.random.normal(42, 3, n),
    "humedad": np.random.normal(75, 10, n),
    "ldr": np.random.randint(200, 800, n),
    "gasNivel": np.random.randint(90, 120, n),
    "nivelRiesgo": "Crítico"
})
critico["gasAlarma"] = (critico["gasNivel"] >= 90).astype(int)

# Unir datasets
sinteticos = pd.concat([bajo, moderado, critico], ignore_index=True)

# Puntuación de riesgo (0–100)
sinteticos['puntuacionRiesgo'] = np.where(
    sinteticos['nivelRiesgo']=='Crítico', np.random.randint(70, 100, sinteticos.shape[0]),
    np.where(sinteticos['nivelRiesgo']=='Moderado', np.random.randint(40, 70, sinteticos.shape[0]),
             np.random.randint(0, 40, sinteticos.shape[0]))
)

# --------------------------
# 3. Unir con datos reales
# --------------------------
df_total = pd.concat([df, sinteticos], ignore_index=True)
print("✅ Dataset final con reales + sintéticos:", df_total.shape)

# Guardar dataset aumentado
df_total.to_csv("riesgos_aumentado.csv", index=False, encoding="utf-8")
print("📂 Dataset aumentado guardado en riesgos_aumentado.csv")

# --------------------------
# 4. Entrenar modelo con datos balanceados
# --------------------------
X = df_total[['edad', 'temperatura', 'humedad', 'ldr', 'gasNivel', 'gasAlarma']]
y = df_total['nivelRiesgo']

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

model = RandomForestClassifier(n_estimators=200, class_weight='balanced', random_state=42)
model.fit(X_train, y_train)

y_pred = model.predict(X_test)
print("\n📊 Reporte de clasificación (datos combinados + balanceados):")
print(classification_report(y_test, y_pred))

# --------------------------
# 5. Guardar el modelo entrenado
# --------------------------
joblib.dump(model, "modelo_riesgo.pkl")
print("💾 Modelo guardado en modelo_riesgo.pkl")
