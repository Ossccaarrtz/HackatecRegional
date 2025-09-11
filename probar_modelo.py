import joblib

# 1. Cargar el modelo y el label encoder
modelo, label_encoder = joblib.load("modelo_riesgo.pkl")

print("✅ Modelo cargado correctamente")

# 2. Preparar un ejemplo de entrada
# Formato: [edad, temperatura, humedad, ldr, led, gasNivel, gasAlarma]
ejemplo = [[35, 36.5, 45, 600, 1, 50, 0]]  
# 👆 cambia estos valores según quieras probar:
# edad=35, temp=36.5°C, hum=45%, luz=600, led encendido, gasNivel=50, gasAlarma=0 (estable)

# 3. Realizar la predicción
pred = modelo.predict(ejemplo)[0]
nivel = label_encoder.inverse_transform([pred])[0]

# 4. Probabilidades por cada clase
probas = modelo.predict_proba(ejemplo)[0]
probas_dict = {
    label_encoder.inverse_transform([i])[0]: float(prob)
    for i, prob in enumerate(probas)
}

# 5. Mostrar resultados
print("🔮 Predicción del modelo:")
print(f"Nivel de riesgo: {nivel}")
print("Probabilidades por clase:", probas_dict)
