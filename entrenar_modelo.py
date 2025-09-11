import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
import joblib

# --------------------------
# 1. Cargar dataset aumentado
# --------------------------
df = pd.read_csv("riesgos_aumentado.csv")
print("✅ Datos cargados:", df.shape)

# --------------------------
# 2. Agregar datos sintéticos extremos de fatiga
# --------------------------
np.random.seed(42)

n = 300  # cantidad de ejemplos extremos

# Fatiga Alta
alto = pd.DataFrame({
    "edad": np.random.randint(20, 60, n),
    "temperatura": np.random.uniform(32, 40, n),
    "humedad": np.random.uniform(65, 90, n),
    "ldr": np.random.randint(800, 1000, n),
    "gasNivel": np.random.randint(40, 80, n),  # placeholder
    "gasAlarma": np.random.randint(0, 2, n)
})

# Fatiga Moderada
moderado = pd.DataFrame({
    "edad": np.random.randint(20, 60, n),
    "temperatura": np.random.uniform(28, 32, n),
    "humedad": np.random.uniform(55, 70, n),
    "ldr": np.random.randint(600, 850, n),
    "gasNivel": np.random.randint(30, 70, n),
    "gasAlarma": np.random.randint(0, 2, n)
})

# Mezclar con el dataset original
df_extra = pd.concat([df, alto, moderado], ignore_index=True)
print("✅ Dataset aumentado con extremos:", df_extra.shape)

# --------------------------
# 3. Modelo de Riesgo (igual)
# --------------------------
X_riesgo = df_extra[["edad", "temperatura", "humedad", "ldr", "gasNivel", "gasAlarma"]]
y_riesgo = df_extra["nivelRiesgo"].fillna("Moderado")  # si faltan etiquetas

X_train, X_test, y_train, y_test = train_test_split(
    X_riesgo, y_riesgo, test_size=0.2, random_state=42, stratify=y_riesgo
)

modelo_riesgo = RandomForestClassifier(
    n_estimators=200, class_weight="balanced", random_state=42
)
modelo_riesgo.fit(X_train, y_train)

y_pred = modelo_riesgo.predict(X_test)
print("\n📊 Reporte Riesgo:")
print(classification_report(y_test, y_pred))

joblib.dump(modelo_riesgo, "modelo_riesgo.pkl")
print("💾 Modelo de riesgo guardado en modelo_riesgo.pkl")

# --------------------------
# 4. Modelo de Fatiga con datos extremos
# --------------------------
print("\n😓 Entrenando modelo de FATIGA con datos extremos...")

df_extra["fatiga_index"] = (
    1.2 * df_extra["temperatura"] +
    1.0 * (df_extra["humedad"] / 10) +
    0.5 * (df_extra["ldr"] / 1000) * 10 -
    0.05 * (df_extra["edad"] / 10)
)

# Cuantiles dinámicos
q33 = df_extra["fatiga_index"].quantile(0.33)
q66 = df_extra["fatiga_index"].quantile(0.66)

print(f"📊 Umbrales dinámicos: Bajo<{q33:.2f}, Moderado<{q66:.2f}, Alto≥{q66:.2f}")

df_extra["fatiga"] = pd.cut(
    df_extra["fatiga_index"],
    bins=[-999, q33, q66, 999],
    labels=["Bajo", "Moderado", "Alto"]
)

print("\n📊 Distribución de clases fatiga:")
print(df_extra["fatiga"].value_counts())

# Balancear clases
min_count = df_extra["fatiga"].value_counts().min()
df_balanced = pd.concat([
    df_extra[df_extra["fatiga"] == clase].sample(min_count, random_state=42)
    for clase in df_extra["fatiga"].dropna().unique()
])

X_fatiga = df_balanced[["edad", "temperatura", "humedad", "ldr"]]
y_fatiga = df_balanced["fatiga"]

X_train_f, X_test_f, y_train_f, y_test_f = train_test_split(
    X_fatiga, y_fatiga, test_size=0.2, random_state=42, stratify=y_fatiga
)

modelo_fatiga = RandomForestClassifier(
    n_estimators=200, class_weight="balanced", random_state=42
)
modelo_fatiga.fit(X_train_f, y_train_f)

y_pred_f = modelo_fatiga.predict(X_test_f)
print("\n📊 Reporte Fatiga:")
print(classification_report(y_test_f, y_pred_f))

joblib.dump(modelo_fatiga, "modelo_fatiga.pkl")
print("💾 Modelo de fatiga guardado en modelo_fatiga.pkl")
