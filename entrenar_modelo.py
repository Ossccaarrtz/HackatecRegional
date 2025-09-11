import pyodbc
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report

# -------------------------------
# 1. Conexión a SQL Server
# -------------------------------
# Ajusta el nombre de la BD y usuario si usas autenticación SQL
conn = pyodbc.connect(
    "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=MSI\\SQLEXPRESS01;"   
        "DATABASE=CascoSeguridad;"           
        "UID=Empleado;"              
        "PWD=Hackaton;"           
        "Encrypt=no;" 
)

# -------------------------------
# 2. Query para extraer los datos
# -------------------------------
query = """
SELECT 
    e.idEmpleado,
    e.edad,
    ds.temperatura,
    ds.humedad,
    ds.ldr,
    ds.led,
    ds.gasNivel,
    ds.gasAlarma,
    r.nivelRiesgo,
    r.puntuacionRiesgo,
    r.fechaHora
FROM RegistroRiesgos r
INNER JOIN DatosSensores ds ON r.idDato = ds.idDato
INNER JOIN Empleado e ON r.idEmpleado = e.idEmpleado;
"""

# -------------------------------
# 3. Cargar en DataFrame y exportar CSV
# -------------------------------
df = pd.read_sql(query, conn)
df.to_csv("riesgos.csv", index=False, encoding="utf-8")
print("✅ Datos exportados a riesgos.csv")
print(df.head())

# -------------------------------
# 4. Entrenar un modelo de ML (Random Forest)
# -------------------------------
# Features y target
X = df[['edad', 'temperatura', 'humedad', 'ldr', 'gasNivel']]
y = df['nivelRiesgo']   # Clasificación (Bajo, Medio, Alto)

# Dividir en entrenamiento y prueba
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42
)

# Modelo
model = RandomForestClassifier(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# Predicciones
y_pred = model.predict(X_test)

print("\n📊 Reporte de clasificación:")
print(classification_report(y_test, y_pred))
