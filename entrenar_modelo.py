import pyodbc
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import joblib

# 1. Conexión
conn = pyodbc.connect(
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=MSI\\SQLEXPRESS01;"
    "DATABASE=CascoSeguridad;"
    "UID=Empleado;"
    "PWD=Hackaton;"
    "Encrypt=no;"
)

# 2. Cargar datos
query = """
SELECT 
    e.edad,
    ds.temperatura,
    ds.humedad,
    ds.ldr,
    ds.led,
    ds.gasNivel,
    ds.gasAlarma,
    r.nivelRiesgo,
    r.puntuacionRiesgo
FROM RegistroRiesgos r
INNER JOIN DatosSensores ds ON r.idDato = ds.idDato
INNER JOIN Empleado e ON r.idEmpleado = e.idEmpleado
"""
df = pd.read_sql(query, conn)

# 3. Codificar etiqueta
le = LabelEncoder()
df["nivelRiesgo"] = le.fit_transform(df["nivelRiesgo"])

# 4. Definir X y y
X = df[["edad","temperatura","humedad","ldr","led","gasNivel","gasAlarma"]]
y = df["nivelRiesgo"]

# 5. Dividir datos
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 6. Entrenar modelo
clf = RandomForestClassifier(n_estimators=200, random_state=42)
clf.fit(X_train, y_train)

# 7. Evaluar
print("Accuracy:", clf.score(X_test, y_test))

# 8. Guardar modelo
joblib.dump((clf, le), "modelo_riesgo.pkl")
print("✅ Modelo guardado como modelo_riesgo.pkl")
