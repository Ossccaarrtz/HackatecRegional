from flask import Flask, request, render_template, jsonify
import datetime
import pyodbc
import json
from flask import render_template
from twilio.rest import Client
from dotenv import load_dotenv
import os
import random
import pandas as pd
import joblib

app = Flask(__name__)

# ==============================
# 🔌 Conexión a SQL Server
# ==============================
def get_connection():
    conn = pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=MSI\\SQLEXPRESS01;"   
        "DATABASE=CascoSeguridad;"           
        "UID=Empleado;"              
        "PWD=Hackaton;"           
        "Encrypt=no;"                 
    )
    return conn

load_dotenv()

account_sid = os.getenv("account_sid")
auth_token = os.getenv("auth_token")
modelo_riesgo = joblib.load("modelo_riesgo.pkl")
modelo_fatiga = joblib.load("modelo_fatiga.pkl")
modelo_anomalias = joblib.load("modelo_anomalias.pkl")


client = Client(account_sid, auth_token)

def enviar_sms_alerta(mensaje):
    try:
        client.messages.create(
            body=mensaje,
            from_="+14439473935",   # tu número de Twilio
            to="+525657627758"     # número del jefe en formato E.164
        )
        print(f"📲 SMS enviado a +525657627758: {mensaje}")
    except Exception as e:
        print(f"❌ Error enviando SMS: {e}")

ultimo_sms = None
cooldown_minutos = 1




# ==============================
# 📄 Conversión de valores a BIT
# ==============================
def to_bit(value):
    """Convierte valores ON/OFF/1/0/True/False en bit para SQL Server"""
    if value in [1, "1", True, "ON", "on"]:
        return 1
    if value in [0, "0", False, "OFF", "off"]:
        return 0
    return None

# ==============================
# ⚠️ EVALUAR RIESGO SIMPLIFICADO
# ==============================
def evaluar_riesgo_empleado(edad, discapacidades, temp, hum, ldr, led, gas_alarm):
    """
    Evalúa el riesgo basado en reglas específicas por edad, discapacidades y sensores.
    Incluye gas_alarm, temperatura, humedad, iluminación y discapacidades.
    """
    discapacidades = (discapacidades or "").lower()
    riesgo_total = 0
    factores_riesgo = []
    alertas_criticas = []
    
    # ================================
    # REGLAS POR TEMPERATURA Y EDAD
    # ================================
    if edad >= 18 and edad <= 30:  # Jóvenes
        if temp >= 40:
            riesgo_total += 35
            alertas_criticas.append("TEMPERATURA CRÍTICA para joven")
        elif temp >= 37:
            riesgo_total += 20
            factores_riesgo.append("Temperatura elevada en joven")
        elif temp >= 35:
            riesgo_total += 10
            factores_riesgo.append("Temperatura moderada en joven")
            
    elif edad >= 31 and edad <= 50:  # Adultos
        if temp >= 38:
            riesgo_total += 40
            alertas_criticas.append("TEMPERATURA CRÍTICA para adulto")
        elif temp >= 35:
            riesgo_total += 25
            factores_riesgo.append("Temperatura elevada en adulto")
        elif temp >= 33:
            riesgo_total += 15
            factores_riesgo.append("Temperatura moderada en adulto")
            
    elif edad > 50:  # Adultos mayores
        if temp >= 35:
            riesgo_total += 45
            alertas_criticas.append("TEMPERATURA CRÍTICA para adulto mayor")
        elif temp >= 32:
            riesgo_total += 30
            factores_riesgo.append("Temperatura elevada en adulto mayor")
        elif temp >= 30:
            riesgo_total += 20
            factores_riesgo.append("Temperatura moderada en adulto mayor")
    
    # ================================
    # REGLAS GAS_ALARM (única fuente de gas)
    # ================================
    if gas_alarm == 1:
        riesgo_total += 50
        alertas_criticas.append("ALARMA CRÍTICA DE GAS activada")
    elif gas_alarm == 0:
        factores_riesgo.append("Gas estable (sin alarma)")
    
    # ================================
    # REGLAS HUMEDAD
    # ================================
    if hum < 20:
        riesgo_total += 25
        alertas_criticas.append("Humedad extremadamente baja (riesgo de deshidratación)")
    elif hum < 30:
        riesgo_total += 15
        factores_riesgo.append("Humedad baja (clima seco)")
    elif hum > 85:
        riesgo_total += 25
        alertas_criticas.append("Humedad extremadamente alta (riesgo de golpe de calor)")
    elif hum > 70:
        riesgo_total += 15
        factores_riesgo.append("Humedad elevada (incomodidad térmica)")
    
    # ================================
    # REGLAS POR DISCAPACIDAD VISUAL
    # ================================
    if "visual" in discapacidades:
        if ldr < 200 and led == 0:
            riesgo_total += 35
            alertas_criticas.append("ZONA OSCURA con discapacidad visual")
        elif ldr < 300:
            riesgo_total += 20
            factores_riesgo.append("Baja iluminación con problema visual")
    
    # ================================
    # REGLAS POR DISCAPACIDAD MOTRIZ
    # ================================
    if "motriz" in discapacidades or "motora" in discapacidades:
        if ldr < 150 and led == 0:
            riesgo_total += 30
            alertas_criticas.append("RIESGO DE CAÍDA con discapacidad motriz")
        elif ldr < 250:
            riesgo_total += 15
            factores_riesgo.append("Posible tropiezo con problema motriz")
    
    # ================================
    # REGLAS POR DISCAPACIDAD AUDITIVA
    # ================================
    if "auditiv" in discapacidades:
        if gas_alarm == 1:
            riesgo_total += 25
            alertas_criticas.append("ALARMA DE GAS activa pero discapacidad auditiva")
    
    # ================================
    # REGLAS POR DISCAPACIDAD RESPIRATORIA
    # ================================
    if "respir" in discapacidades:  # "respiratorio" o "respiratoria"
        if gas_alarm == 1:
            riesgo_total += 40
            alertas_criticas.append("ALARMA DE GAS crítica para empleado con discapacidad respiratoria")
        else:
            riesgo_total += 15
            factores_riesgo.append("Empleado con discapacidad respiratoria expuesto (aunque sin alarma)")
    
    # ================================
    # REGLAS COMBINADAS
    # ================================
    if edad > 50 and gas_alarm == 1 and temp >= 32:
        riesgo_total += 25
        alertas_criticas.append("COMBINACIÓN CRÍTICA: Edad+Gas+Temperatura")
    
    # Limitar riesgo máximo
    riesgo_total = min(riesgo_total, 100)
    
    # CLASIFICACIÓN DEL RIESGO
    if len(alertas_criticas) > 0 or riesgo_total >= 70:
        nivel = "Crítico"
    elif riesgo_total >= 50:
        nivel = "Alto"
    elif riesgo_total >= 30:
        nivel = "Moderado"
    else:
        nivel = "Bajo"
    
    return {
        'puntuacion': riesgo_total,
        'nivel': nivel,
        'factores': factores_riesgo,
        'alertas_criticas': alertas_criticas
    }






# ==============================
# 📊 REGISTRAR RIESGO EN BD
# ==============================
import datetime   # 👈 así lo dejas arriba

def registrar_riesgo(idDato, idEmpleado, evaluacion_riesgo):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        if evaluacion_riesgo['puntuacion'] >= 30:
            factores_json = json.dumps({
                'factores': evaluacion_riesgo['factores'],
                'alertas_criticas': evaluacion_riesgo['alertas_criticas']
            }, ensure_ascii=False)
            
            fecha_actual = datetime.datetime.now()   # 👈 aquí

            cursor.execute("""
                INSERT INTO RegistroRiesgos (
                    idDato, idEmpleado, nivelRiesgo, puntuacionRiesgo, factoresRiesgo, fechaHora
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                idDato,
                idEmpleado,
                evaluacion_riesgo['nivel'],
                evaluacion_riesgo['puntuacion'],
                factores_json,
                fecha_actual
            ))
            
            conn.commit()
            print(f"🚨 Riesgo {evaluacion_riesgo['nivel']} registrado para empleado {idEmpleado} (idDato: {idDato})")
        
        cursor.close()
        conn.close()
        return True
    except Exception as e:
        print(f"❌ Error registrando riesgo: {e}")
        return False


# ==============================
# 🤖 EVALUACIÓN Y REGISTRO DE RIESGO
# ==============================
def evaluar_y_registrar_riesgo(idDato, idEmpleado):
    global ultimo_sms
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                e.nombre,
                e.edad,
                ISNULL(STUFF((
                    SELECT ', ' + d.nombre
                    FROM EmpleadoDiscapacidad ed
                    INNER JOIN Discapacidad d ON ed.idDiscapacidad = d.idDiscapacidad
                    WHERE ed.idEmpleado = e.idEmpleado
                    FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), '') AS discapacidades,
                ds.temperatura,
                ds.humedad,
                ds.ldr,
                ds.led,
                ds.gasAlarma
            FROM Empleado e
            INNER JOIN DatosSensores ds ON ds.idEmpleado = e.idEmpleado
            WHERE e.idEmpleado = ? AND ds.idDato = ?
        """, (idEmpleado, idDato))
        
        result = cursor.fetchone()
        cursor.close()
        conn.close()
        
        if result:
            nombre, edad, discapacidades, temp, hum, ldr, led, gas_alarm = result
            
            # Evaluar riesgo
            evaluacion = evaluar_riesgo_empleado(edad, discapacidades, temp, hum, ldr, led, gas_alarm)
            
            # Registrar riesgo
            registrar_riesgo(idDato, idEmpleado, evaluacion)

            # 🚨 Si es crítico, evaluar envío de SMS
            if evaluacion['nivel'] == 'Crítico':
                ahora = datetime.datetime.now()
                if not ultimo_sms or (ahora - ultimo_sms).total_seconds() > cooldown_minutos * 60:
                    mensaje = f"🚨 ALERTA CRÍTICA: {nombre} en riesgo. Factores: {', '.join(evaluacion['alertas_criticas'])}"
                    enviar_sms_alerta(mensaje)
                    ultimo_sms = ahora
                    print("📲 SMS enviado (alerta crítica)")
                else:
                    print("⏳ SMS no enviado (cooldown activo)")
                    
    except Exception as e:
        print(f"❌ Error en evaluación: {e}")


# ==============================
# 📡 Variable para guardar último dato recibido
# ==============================
ultimo_dato = {
    "temp": None,
    "hum": None,
    "ldr": None,
    "led": None,
    "gas": None,
    "gas_alarm": None,
    "hora": None
}

# ==============================
# 🔥 Ruta para recibir datos (cada 2 segundos desde Arduino)
# ==============================
@app.route("/datos", methods=["POST"])
def recibir_datos():
    global ultimo_dato
    data = request.get_json()
    if data:
        # Guardar en variable
        ultimo_dato["temp"] = data.get("temp")
        ultimo_dato["hum"] = data.get("hum")
        ultimo_dato["ldr"] = data.get("ldr")
        ultimo_dato["led"] = to_bit(data.get("led"))
        ultimo_dato["gas"] = data.get("gas")
        ultimo_dato["gas_alarm"] = to_bit(data.get("gas_alarm"))
        ultimo_dato["hora"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        print("✅ Datos recibidos:", ultimo_dato)

        # Guardar en BD y obtener el ID generado
        try:
            conn = get_connection()
            cursor = conn.cursor()

            cursor.execute("""
                INSERT INTO DatosSensores (
                    idEmpleado, temperatura, humedad, ldr, led, gasNivel, gasAlarma, fechaHora
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                1,  # 👈 idEmpleado (ejemplo fijo, luego lo puedes manejar dinámico)
                ultimo_dato["temp"],
                ultimo_dato["hum"],
                ultimo_dato["ldr"],
                ultimo_dato["led"],
                ultimo_dato["gas"],
                ultimo_dato["gas_alarm"],
                ultimo_dato["hora"]
            ))

            # Obtener el ID del registro insertado
            cursor.execute("SELECT @@IDENTITY")
            idDato = cursor.fetchone()[0]
            
            conn.commit()
            cursor.close()
            conn.close()
            
            print(f"💾 Insert realizado en BD con idDato: {idDato}")
            
            # 🚨 EVALUAR RIESGO AUTOMÁTICAMENTE
            evaluar_y_registrar_riesgo(idDato, 1)  # Para empleado ID 1

        except Exception as e:
            print("❌ Error insertando en BD:", e)

    return jsonify({"status": "ok", "mensaje": "Datos guardados"})

# ==============================
# 📤 Ruta para obtener últimos datos
# ==============================
@app.route("/get_datos")
def get_datos():
    return jsonify(ultimo_dato)

# ==============================
# 👤 Ruta para obtener empleado
# ==============================
@app.route("/empleado/<int:idEmpleado>", methods=["GET"])
def get_empleado(idEmpleado):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Query con JOINs para traer la info legible
        cursor.execute("""
            SELECT 
                e.idEmpleado,
                e.nombre,
                e.edad,
                g.descripcion AS genero,
                a.nombre AS area,
                p.nombre AS puesto,
                e.fechaIngreso,
                ISNULL(STUFF((
                    SELECT ', ' + d.nombre
                    FROM EmpleadoDiscapacidad ed
                    INNER JOIN Discapacidad d ON ed.idDiscapacidad = d.idDiscapacidad
                    WHERE ed.idEmpleado = e.idEmpleado
                    FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), 'Ninguna') AS discapacidades
            FROM Empleado e
            INNER JOIN Genero g ON e.idGenero = g.idGenero
            INNER JOIN Area a ON e.idArea = a.idArea
            INNER JOIN Puesto p ON e.idPuesto = p.idPuesto
            WHERE e.idEmpleado = ?
        """, (idEmpleado,))

        row = cursor.fetchone()
        cursor.close()
        conn.close()

        if row:
            empleado = {
                "idEmpleado": row.idEmpleado,
                "nombre": row.nombre,
                "edad": row.edad,
                "genero": row.genero,
                "area": row.area,
                "puesto": row.puesto,
                "fechaIngreso": row.fechaIngreso.strftime("%Y-%m-%d"),
                "discapacidades": row.discapacidades
            }
            return jsonify(empleado)
        else:
            return jsonify({"error": "Empleado no encontrado"}), 404

    except Exception as e:
        print("❌ Error en get_empleado:", e)
        return jsonify({"error": "Error al obtener empleado"}), 500

# ==============================
# ⚠️ RUTA DE CÁLCULO DE RIESGO (usando último dato)
# ==============================
@app.route("/riesgo/<int:idEmpleado>", methods=["GET"])
def calcular_riesgo(idEmpleado):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # =============================
        # Obtener datos del empleado
        # =============================
        cursor.execute("""
            SELECT 
                e.idEmpleado,
                e.nombre,
                e.edad,
                ISNULL(STUFF((
                    SELECT ', ' + d.nombre
                    FROM EmpleadoDiscapacidad ed
                    INNER JOIN Discapacidad d ON ed.idDiscapacidad = d.idDiscapacidad
                    WHERE ed.idEmpleado = e.idEmpleado
                    FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 2, ''), '') AS discapacidades
            FROM Empleado e
            WHERE e.idEmpleado = ?
        """, (idEmpleado,))
        empleado = cursor.fetchone()

        if not empleado:
            return jsonify({"error": "Empleado no encontrado"}), 404

        # =============================
        # Obtener último dato de sensores
        # =============================
        cursor.execute("""
            SELECT TOP 1 temperatura, humedad, ldr, led, gasNivel, gasAlarma, fechaHora
            FROM DatosSensores
            WHERE idEmpleado = ?
            ORDER BY fechaHora DESC
        """, (idEmpleado,))
        sensor = cursor.fetchone()

        cursor.close()
        conn.close()

        if not sensor:
            return jsonify({"error": "No hay datos de sensores"}), 404

        # =============================
        # Calcular riesgo con nuevas reglas
        # =============================
        edad = empleado.edad
        discapacidades = empleado.discapacidades
        temp, hum, ldr, led, gas, gas_alarm, fechaHora = sensor

        evaluacion = evaluar_riesgo_empleado(edad, discapacidades, temp, hum, ldr, led, gas_alarm)

        return jsonify({
            "idEmpleado": empleado.idEmpleado,
            "nombre": empleado.nombre,
            "edad": edad,
            "discapacidades": empleado.discapacidades,
            "riesgo": evaluacion['puntuacion'],
            "nivel": evaluacion['nivel'],
            "factores": evaluacion['factores'],
            "alertas_criticas": evaluacion['alertas_criticas'],
            "ultimoRegistro": fechaHora.strftime("%Y-%m-%d %H:%M:%S")
        })

    except Exception as e:
        print("❌ Error en calcular_riesgo:", e)
        return jsonify({"error": "Error interno"}), 500

# ==============================
# 📋 HISTORIAL DE RIESGOS CON DATOS DE SENSORES
# ==============================
@app.route("/historial_riesgos/<int:idEmpleado>", methods=["GET"])
def get_historial_riesgos(idEmpleado):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                r.idRegistro,
                r.nivelRiesgo,
                r.puntuacionRiesgo,
                r.factoresRiesgo,
                e.nombre,
                -- Datos del sensor mediante JOIN
                ds.temperatura,
                ds.humedad,
                ds.gasNivel,
                ds.ldr,
                ds.led,
                ds.gasAlarma,
                ds.fechaHora
            FROM RegistroRiesgos r
            INNER JOIN Empleado e ON r.idEmpleado = e.idEmpleado
            INNER JOIN DatosSensores ds ON r.idDato = ds.idDato
            WHERE r.idEmpleado = ?
            ORDER BY ds.fechaHora DESC
        """, (idEmpleado,))
        
        registros = []
        for row in cursor.fetchall():
            factores = json.loads(row.factoresRiesgo) if row.factoresRiesgo else {}
            registros.append({
                "id": row.idRegistro,
                "nivel": row.nivelRiesgo,
                "puntuacion": row.puntuacionRiesgo,
                "factores": factores,
                "empleado": row.nombre,
                "datosSensor": {
                    "temperatura": float(row.temperatura) if row.temperatura else None,
                    "humedad": float(row.humedad) if row.humedad else None,
                    "gasNivel": float(row.gasNivel) if row.gasNivel else None,
                    "ldr": row.ldr,
                    "led": bool(row.led),
                    "gasAlarma": bool(row.gasAlarma),
                    "fechaHora": row.fechaHora.strftime("%Y-%m-%d %H:%M:%S")
                }
            })
        
        cursor.close()
        conn.close()
        
        return jsonify(registros)
        
    except Exception as e:
        print("❌ Error en historial_riesgos:", e)
        return jsonify({"error": "Error interno"}), 500
    

@app.route("/perfil_seguridad/<int:idEmpleado>", methods=["GET"])
def perfil_seguridad(idEmpleado):
    try:
        conn = get_connection()
        cur = conn.cursor()

        # Obtener edad del empleado (para reglas de calor extremo)
        cur.execute("SELECT edad FROM Empleado WHERE idEmpleado = ?", (idEmpleado,))
        row = cur.fetchone()
        if not row:
            return jsonify({"error": "Empleado no encontrado"}), 404
        edad = row[0]

        # Reglas de temperatura por edad
        if edad < 30:
            temp_limite = 37
        elif edad <= 50:
            temp_limite = 35
        else:
            temp_limite = 32

        # Query de métricas
        cur.execute("""
            SELECT 
                COUNT(CASE WHEN temperatura >= ? THEN 1 END) AS calor_extremo,
                COUNT(CASE WHEN gasAlarma = 1 THEN 1 END) AS alarmas_gas,
                COUNT(CASE WHEN ldr < 200 AND led = 0 THEN 1 END) AS baja_visibilidad,
                AVG(humedad) AS humedad_promedio,
                COUNT(*) AS total_registros
            FROM DatosSensores
            WHERE idEmpleado = ?
        """, (temp_limite, idEmpleado))

        r = cur.fetchone()
        cur.close(); conn.close()

        if not r or r.total_registros == 0:
            return jsonify({"error": "No hay datos de sensores"}), 404

        perfil = {
            "idEmpleado": idEmpleado,
            "edad": edad,
            "tiempo_calor_extremo": int(r.calor_extremo),
            "veces_alarma_gas": int(r.alarmas_gas),
            "tiempo_baja_visibilidad": int(r.baja_visibilidad),
            "humedad_promedio": round(float(r.humedad_promedio or 0), 2),
            "total_registros": int(r.total_registros)
        }
        return jsonify(perfil)

    except Exception as e:
        print("❌ Error en perfil_seguridad:", e)
        return jsonify({"error": "Error interno"}), 500
    
@app.route("/perfil/<int:idEmpleado>")
def perfil_seguridad_view(idEmpleado):
      return render_template("perfil_seguridad.html", idEmpleado=idEmpleado)

def generar_datos_ficticios(idEmpleado):
    """Genera lecturas ficticias seguras para un empleado (no generan riesgos)."""
    return {
        "temp": round(random.uniform(22, 30), 1),     # Temperatura normal
        "hum": round(random.uniform(40, 60), 1),      # Humedad cómoda
        "ldr": random.randint(400, 800),              # Buena iluminación
        "led": 1,                                     # LED encendido
        "gas": round(random.uniform(50, 150), 1),     # Gas bajo
        "gas_alarm": 0,                               # Siempre estable
        "hora": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

@app.route("/simular/<int:idEmpleado>", methods=["POST"])
def simular_datos(idEmpleado):
    try:
        data = generar_datos_ficticios(idEmpleado)

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO DatosSensores (
                idEmpleado, temperatura, humedad, ldr, led, gasNivel, gasAlarma, fechaHora
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            idEmpleado,
            data["temp"],
            data["hum"],
            data["ldr"],
            data["led"],
            data["gas"],
            data["gas_alarm"],
            data["hora"]
        ))

        cursor.execute("SELECT @@IDENTITY")
        idDato = cursor.fetchone()[0]

        conn.commit()
        cursor.close()
        conn.close()

        evaluar_y_registrar_riesgo(idDato, idEmpleado)  # 🚨 evalúa riesgo con tus reglas

        return jsonify({"status": "ok", "empleado": idEmpleado, "dato": data})

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    

import threading

def simular_periodicamente():
    empleados_ficticios = [2, 3, 4]  # 👈 IDs de empleados ficticios
    for emp in empleados_ficticios:
        try:
            generar = generar_datos_ficticios(emp)
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO DatosSensores (idEmpleado, temperatura, humedad, ldr, led, gasNivel, gasAlarma, fechaHora)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                emp, generar["temp"], generar["hum"], generar["ldr"], generar["led"],
                generar["gas"], generar["gas_alarm"], generar["hora"]
            ))
            cursor.execute("SELECT @@IDENTITY")
            idDato = cursor.fetchone()[0]
            conn.commit()
            cursor.close()
            conn.close()
            evaluar_y_registrar_riesgo(idDato, emp)
        except Exception as e:
            print("Error simulando:", e)

    # Repetir cada 10 segundos
    threading.Timer(10, simular_periodicamente).start()

# 🔥 Activar simulación automática al iniciar Flask
simular_periodicamente()


@app.route("/api/empleados_con_prediccion", methods=["GET"])
def empleados_con_prediccion():
    try:
        conn = get_connection()
        cur = conn.cursor()

        cur.execute("""
            SELECT e.idEmpleado, e.nombre, e.edad,
                   ISNULL(STUFF((
                     SELECT ', ' + d.nombre
                     FROM EmpleadoDiscapacidad ed
                     INNER JOIN Discapacidad d ON ed.idDiscapacidad = d.idDiscapacidad
                     WHERE ed.idEmpleado = e.idEmpleado
                     FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), ''), 'Ninguna') AS discapacidades
            FROM Empleado e
        """)
        empleados = cur.fetchall()

        lista = []
        for emp in empleados:
            # Último sensor
            cur.execute("""
                SELECT TOP 1 temperatura, humedad, ldr, led, gasNivel, gasAlarma, fechaHora
                FROM DatosSensores WHERE idEmpleado = ?
                ORDER BY fechaHora DESC
            """, (emp.idEmpleado,))
            s = cur.fetchone()
            ultimo = None
            if s:
                ultimo = {
                    "temperatura": float(s.temperatura) if s.temperatura else None,
                    "humedad": float(s.humedad) if s.humedad else None,
                    "ldr": s.ldr,
                    "led": s.led,
                    "gasNivel": float(s.gasNivel) if s.gasNivel else None,
                    "gasAlarma": s.gasAlarma,
                    "fechaHora": s.fechaHora.strftime("%Y-%m-%d %H:%M:%S")
                }
            
            lista.append({
                "idEmpleado": emp.idEmpleado,
                "nombre": emp.nombre,
                "edad": emp.edad,
                "discapacidades": emp.discapacidades,
                "ultimoSensor": ultimo
            })
        
        cur.close(); conn.close()
        return jsonify(lista)

    except Exception as e:
        print("❌ Error en empleados_con_prediccion:", e)
        return jsonify({"error": "Error interno"}), 500

@app.route('/api/metricas')
def get_metricas():
    conn = get_connection()
    cursor = conn.cursor()

    query = """
    SELECT 
        idEmpleado,
        Fecha,
        Hora,
        TempPromedio,
        HumedadPromedio,
        GasPromedio,
        GasMaximo,
        LuzPromedio,
        AlarmasActivadas,
        IndiceExposicion,
        HoraSegura
    FROM vw_metricas_sensores
    """

    cursor.execute(query)
    rows = cursor.fetchall()

    data = []
    for row in rows:
        data.append({
            "idEmpleado": row.idEmpleado,
            "fecha": str(row.Fecha),
            "hora": row.Hora,
            "tempPromedio": float(row.TempPromedio),
            "humedadPromedio": float(row.HumedadPromedio),
            "gasPromedio": float(row.GasPromedio),
            "gasMaximo": float(row.GasMaximo),
            "luzPromedio": float(row.LuzPromedio),
            "alarmasActivadas": int(row.AlarmasActivadas),
            "indiceExposicion": float(row.IndiceExposicion),
            "horaSegura": row.HoraSegura
        })

    return jsonify(data)


@app.route('/api/empleados')
def get_empleados():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT idEmpleado FROM datosSensores ORDER BY idEmpleado")
        rows = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify([row[0] for row in rows])
    except Exception as e:
        print("❌ Error en get_empleados:", e)
        return jsonify([])
    

@app.route("/api/recomendaciones", methods=["GET"])
def get_recomendaciones():
    try:
        conn = get_connection()
        cur = conn.cursor()

        # Traer todas las fechas de métricas por empleado
        cur.execute("""
            SELECT m.idEmpleado, m.Fecha, m.TempPromedio, m.HumedadPromedio,
                   m.GasPromedio, m.GasMaximo, m.AlarmasActivadas, m.IndiceExposicion,
                   e.nombre, e.edad
            FROM vw_metricas_sensores m
            INNER JOIN Empleado e ON m.idEmpleado = e.idEmpleado
            ORDER BY m.idEmpleado, m.Fecha
        """)
        rows = cur.fetchall()

        recomendaciones = []
        for row in rows:
            idEmpleado = row.idEmpleado

            # 🔹 Traer discapacidades en un query separado
            cur2 = conn.cursor()
            cur2.execute("""
                SELECT d.nombre
                FROM EmpleadoDiscapacidad ed
                INNER JOIN Discapacidad d ON ed.idDiscapacidad = d.idDiscapacidad
                WHERE ed.idEmpleado = ?
            """, (idEmpleado,))
            discapacidades_list = [r.nombre for r in cur2.fetchall()]
            cur2.close()

            discapacidades = ", ".join(discapacidades_list) if discapacidades_list else "Ninguna"

            # Generar sugerencias únicas
            sugerencias = set()
            if row.IndiceExposicion > 70:
                sugerencias.add(" Alta exposición → recomendar rotación de área")
            if row.AlarmasActivadas > 20:
                sugerencias.add(" Exceso de alarmas → capacitación en seguridad")
            if row.TempPromedio > 30 and row.HumedadPromedio > 60:
                sugerencias.add(" Calor y humedad altos → descanso obligatorio")
            if row.GasMaximo > 800 or row.GasPromedio > 300:
                sugerencias.add(" Gas elevado → revisar ventilación")

            disc_lower = discapacidades.lower()
            if "respir" in disc_lower and (row.GasMaximo > 200 or row.GasPromedio > 150):
                sugerencias.add("⚠️ Riesgo crítico por discapacidad respiratoria → traslado inmediato")
            if "visual" in disc_lower and row.IndiceExposicion > 50:
                sugerencias.add("⚠️ Riesgo por baja visibilidad → reforzar iluminación o cambio de área")
            if "motriz" in disc_lower and row.IndiceExposicion > 50:
                sugerencias.add("⚠️ Riesgo de tropiezos por discapacidad motriz → revisar entorno de trabajo")
            if "auditiv" in disc_lower and row.AlarmasActivadas > 0:
                sugerencias.add("⚠️ Alarma no percibida por discapacidad auditiva → implementar señal visual/vibración")

            if not sugerencias:
                sugerencias.add("✅ Condiciones seguras → sin acción requerida")

            recomendaciones.append({
                "idEmpleado": idEmpleado,
                "nombre": row.nombre,
                "edad": row.edad,
                "fecha": str(row.Fecha),
                "discapacidades": discapacidades,
                "recomendaciones": list(sugerencias)
            })

        conn.close()
        return jsonify(recomendaciones)

    except Exception as e:
        print("❌ Error en get_recomendaciones:", e)
        return jsonify({"error": "Error generando recomendaciones"}), 500
    
@app.route("/api/prediccion", methods=["POST"])
def prediccion_riesgo():
    try:
        data = request.get_json()
        
        # Validar que vengan todos los datos
        required = ["edad", "temperatura", "humedad", "ldr", "gasNivel", "gasAlarma"]
        for r in required:
            if r not in data:
                return jsonify({"error": f"Falta el campo {r}"}), 400

        # Convertir a DataFrame para el modelo
        df = pd.DataFrame([{
            "edad": data["edad"],
            "temperatura": data["temperatura"],
            "humedad": data["humedad"],
            "ldr": data["ldr"],
            "gasNivel": data["gasNivel"],
            "gasAlarma": data["gasAlarma"]
        }])

        # Hacer predicción
        pred = modelo_riesgo.predict(df)[0]
        prob = modelo_riesgo.predict_proba(df)[0]

        return jsonify({
            "prediccion": pred,
            "probabilidades": {
                clase: float(prob[i]) for i, clase in enumerate(modelo_riesgo.classes_)
            }
        })
    
    

    except Exception as e:
        print("❌ Error en /api/prediccion:", e)
        return jsonify({"error": str(e)}), 500
    
@app.route("/predictivo")
def predictivo():
    return render_template("predictivo.html")


@app.route("/api/fatiga", methods=["POST"])
def prediccion_fatiga():
    try:
        data = request.get_json()

        # usamos solo las variables relevantes
        df = pd.DataFrame([{
            "edad": data["edad"],
            "temperatura": data["temperatura"],
            "humedad": data["humedad"],
            "ldr": data["ldr"]
        }])

        pred = modelo_fatiga.predict(df)[0]
        prob = modelo_fatiga.predict_proba(df)[0]

        return jsonify({
            "prediccion": pred,
            "probabilidades": {
                clase: float(prob[i]) for i, clase in enumerate(modelo_fatiga.classes_)
            }
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    
@app.route("/api/anomalias", methods=["POST"])
def detectar_anomalias():
    try:
        data = request.get_json()

        df = pd.DataFrame([{
    "temperatura": data["temperatura"],
    "humedad": data["humedad"],
    "ldr": data["ldr"],
    "gasNivel": data["gasNivel"]  # 👈 corregido
}])


        pred = modelo_anomalias.predict(df)[0]   # -1 = anómalo, 1 = normal
        score = modelo_anomalias.decision_function(df)[0]

        return jsonify({
            "resultado": "Anómalo" if pred == -1 else "Normal",
            "score": float(score)
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500











# ==============================
#  Página principal
# ==============================
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


# ==============================
# 🚀 Run
# ==============================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=False)