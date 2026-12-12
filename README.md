# Tinta (Flask)

Blog con usuarios, roles (usuario/admin), categorías, perfiles, comentarios,
configuración de cuenta, panel de administración y modo oscuro.

## Instalar y correr
    python -m venv venv
    venv\Scripts\activate        (Windows)  |  source venv/bin/activate (Mac/Linux)
    pip install -r requirements.txt
    python app.py
Abre http://127.0.0.1:5000

## Roles
- El PRIMER usuario registrado es administrador automáticamente.
- El admin gestiona usuarios, posts y categorías desde /admin.

## Personalizar
En app.py cambia BLOG_NAME y BLOG_TAGLINE para poner el nombre de tu blog.
