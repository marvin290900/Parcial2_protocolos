import os
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional
from ldap3 import Server, Connection, ALL, SUBTREE
from ldap3 import MODIFY_REPLACE

app = FastAPI(title="API de Gestión SIP Nativa - FMO UES")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

LDAP_SERVER = 'ldap://127.0.0.1:389'
LDAP_USER = 'cn=admin,dc=fmo,dc=local'
LDAP_PASSWORD = 'adminpassword'
BASE_DN = 'ou=people,dc=fmo,dc=local'

class ClienteSIP(BaseModel):
    nombre: str
    apellido: str
    extension: str
    password: Optional[str] = None

def conectar_ldap():
    try:
        server = Server(LDAP_SERVER, connect_timeout=5)
        conn = Connection(server, user=LDAP_USER, password=LDAP_PASSWORD, auto_bind=True)
        return conn
    except Exception as e:
        print(f"\n error conexión LDAP: {str(e)} \n", flush=True)
        return None

def sincronizar_con_asterisk():
    print("--> Iniciando sincronización reactiva con Asterisk...", flush=True)
    conn = conectar_ldap()
    if not conn:
        print("Error: No se pudo conectar a LDAP para actualizar Asterisk.", flush=True)
        return
    try:
        conn.search(search_base=BASE_DN,
                    search_filter='(objectClass=sipAccount)',
                    search_scope=SUBTREE,
                    attributes=['cn', 'sn', 'sipExtension', 'sipPassword'])
        
        contenido = "; CONFIGURACION GENERADA EN TIEMPO REAL - RELOAD AUTOMATICO\n\n"
        
        for entry in conn.entries:
            ext = str(entry.sipExtension)
            secret = str(entry.sipPassword)
            
            nombre = str(entry.cn) if 'cn' in entry else ""
            apellido = str(entry.sn) if 'sn' in entry else ""
            caller_id_string = f'"{nombre} {apellido}" <{ext}>'
            
            contenido += f"""[{ext}]
type=endpoint
context=from-internal
allow=!all,g722,gsm,alaw,ulaw
direct_media=no
trust_id_outbound=yes
device_state_busy_at=1
dtmf_mode=rfc4733
auth={ext}
aors={ext}
transport=transport-udp
callerid={caller_id_string}
rtp_symmetric=yes

[{ext}]
type=auth
auth_type=userpass
username={ext}
password={secret}

[{ext}]
type=aor
max_contacts=2

"""

        with open("/etc/asterisk/pjsip_ldap_users.conf", "w") as f:
            f.write(contenido)
        print("--> ¡Archivo pjsip_ldap_users.conf actualizado con éxito!", flush=True)
        
        os.system('sudo asterisk -rx "pjsip reload" > /dev/null 2>&1')
        print("--> [AUTOMÁTICO] Módulo PJSIP recargado internamente en Asterisk.", flush=True)
        
    except Exception as e:
        print(f"¡ERROR CRÍTICO EN SINCRONIZACIÓN!: {str(e)}", flush=True)
    finally:
        conn.unbind()

@app.get("/api/usuarios")
def obtener_usuarios_sip():
    conn = conectar_ldap()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar al servidor OpenLDAP")
    try:
        conn.search(search_base=BASE_DN,
                    search_filter='(objectClass=sipAccount)',
                    search_scope=SUBTREE,
                    attributes=['cn', 'sn', 'sipExtension'])
        
        usuarios = []
        for entry in conn.entries:
            usuarios.append({
                "nombre": str(entry.cn),
                "apellido": str(entry.sn),
                "extension": str(entry.sipExtension),
                "contexto": 'from-internal'
            })
        return usuarios
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.unbind()

@app.post("/api/usuarios")
def crear_usuario_sip(usuario: ClienteSIP, background_tasks: BackgroundTasks):
    if not usuario.password or usuario.password.strip() == "":
        raise HTTPException(status_code=400, detail="La contraseña es obligatoria para nuevos usuarios")
    conn = conectar_ldap()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar al servidor OpenLDAP")

    user_dn = f"sipExtension={usuario.extension},{BASE_DN}"

    attrs = {
        'objectClass': ['top', 'person', 'sipAccount'],
        'cn': usuario.nombre,
        'sn': usuario.apellido,
        'sipExtension': usuario.extension,
        'sipUsername': usuario.extension,
        'sipPassword': usuario.password
    }

    try:
        conn.add(user_dn, attributes=attrs)
        if conn.result['description'] == 'success':
            background_tasks.add_task(sincronizar_con_asterisk)  
            return {"status": "success", "message": f"Cuenta SIP {usuario.extension} creada con éxito de forma nativa"}
        else:
            raise HTTPException(status_code=400, detail=conn.result['message'])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.unbind()

@app.delete("/api/usuarios/{extension}")
def eliminar_usuario_sip(extension: str, background_tasks: BackgroundTasks):
    conn = conectar_ldap()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar al servidor OpenLDAP")
    user_dn = f"sipExtension={extension},{BASE_DN}"

    try:
        conn.delete(user_dn)
        if conn.result['description'] == 'success':
            background_tasks.add_task(sincronizar_con_asterisk)
            return {"status": "success", "message": f"Cuenta SIP {extension} eliminada de LDAP"}
        else:
            raise HTTPException(status_code=400, detail=conn.result['message'])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.unbind()

@app.put("/api/usuarios/{extension}")
def actualizar_usuario_sip(extension: str, usuario: ClienteSIP, background_tasks: BackgroundTasks):
    conn = conectar_ldap()
    if not conn:
        raise HTTPException(status_code=500, detail="No se pudo conectar al servidor OpenLDAP")
    user_dn = f"sipExtension={extension},{BASE_DN}"

    cambios = {
        'cn': [(MODIFY_REPLACE, [usuario.nombre])],
        'sn': [(MODIFY_REPLACE, [usuario.apellido])]
    }
    if usuario.password and usuario.password.strip() != "":
        cambios['sipPassword'] = [(MODIFY_REPLACE, [usuario.password])]

    try:
        conn.modify(user_dn, cambios)
        if conn.result['description'] == 'success':
            background_tasks.add_task(sincronizar_con_asterisk)
            return {"status": "success", "message": f"Cuenta SIP {extension} actualizada con éxito"}
        else:
            raise HTTPException(status_code=400, detail=conn.result['message'])
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        conn.unbind()
