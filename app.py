from flask import Flask, render_template, request, flash, session, redirect, url_for
from flask_mail import Mail, Message
import random
import sqlite3
import re
from contextlib import closing

app = Flask(__name__)
app.secret_key = 'tu_clave_secreta_aqui'

# Configuración de correo
app.config.update(
    MAIL_SERVER='smtp.gmail.com',
    MAIL_PORT=587,
    MAIL_USE_TLS=True,
    MAIL_USERNAME='ch.cabrera03@gmail.com',
    MAIL_PASSWORD='kskq zmeq xyuw jsbk',
    MAIL_DEFAULT_SENDER='ch.cabrera03@gmail.com',
    MAIL_DEBUG=True,
)

mail = Mail(app)
DATABASE = 'verified_emails.db'

def init_db():
    with closing(sqlite3.connect(DATABASE)) as db:
        with db:
            db.execute('''
                CREATE TABLE IF NOT EXISTS verified (
                    email TEXT PRIMARY KEY,
                    password TEXT
                )
            ''')

def is_verified(email):
    with sqlite3.connect(DATABASE) as db:
        cursor = db.execute('SELECT 1 FROM verified WHERE email = ?', (email,))
        return cursor.fetchone() is not None

def add_verified(email, password):
    with sqlite3.connect(DATABASE) as db:
        try:
            db.execute('INSERT INTO verified (email, password) VALUES (?, ?)', (email, password))
            db.commit()
            return True
        except sqlite3.IntegrityError:
            return False

def remove_verified(email):
    with sqlite3.connect(DATABASE) as db:
        db.execute('DELETE FROM verified WHERE email = ?', (email,))
        db.commit()

def es_contrasena_segura(password):
    """Valida que la contraseña cumpla con los requisitos de seguridad."""
    if len(password) < 12:
        return False
    if not re.search(r'[A-Z]', password):
        return False
    if not re.search(r'[a-z]', password):
        return False
    if not re.search(r'\d', password):
        return False
    if not re.search(r'[^\w\s]', password):
        return False
    return True

def es_correo_gmail_valido(email):
    """Valida que el correo sea de Gmail con terminaciones válidas y nombre entre 6 y 30 caracteres."""
    patron = r'^([a-zA-Z0-9._%+-]{6,30})@gmail\.(com|com\.mx|mx)$'
    match = re.match(patron, email)
    return match is not None

@app.route('/', methods=['GET', 'POST'])
def solicitar_correo():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        if not email or not password or not confirm_password:
            flash('Todos los campos son obligatorios.')
            return render_template('solicitar_correo.html')

        if not es_correo_gmail_valido(email):
            flash('El correo debe ser de Gmail y terminar en .com, .mx o .com.mx, y el nombre del correo debe tener entre 6 y 30 caracteres.')
            return render_template('solicitar_correo.html')

        if password != confirm_password:
            flash('Las contraseñas no coinciden.')
            return render_template('solicitar_correo.html')

        if not es_contrasena_segura(password):
            flash('La contraseña debe tener al menos 12 caracteres, una mayúscula, una minúscula, un número y un símbolo.')
            return render_template('solicitar_correo.html')

        if is_verified(email):
            flash(f'El correo {email} ya está verificado.')
            return render_template('solicitar_correo.html')

        codigo = str(random.randint(100000, 999999))

        try:
            msg = Message(
                subject='Tu código de verificación',
                sender=email,
                recipients=[email],
                body=f'Hola,\n\nTu código de verificación es: {codigo}\n\nNo compartas este código con nadie.'
            )
            mail.send(msg)
            flash(f'Código enviado correctamente al correo {email}. Revisa tu bandeja de entrada y spam.')
            session['verification_code'] = codigo
            session['email'] = email
            session['password'] = password
            return redirect(url_for('verificar_codigo'))
        except Exception as e:
            flash(f'Error enviando correo: {e}')

    return render_template('solicitar_correo.html')

@app.route('/verificar', methods=['GET', 'POST'])
def verificar_codigo():
    if ('verification_code' not in session
        or 'email' not in session
        or 'password' not in session):
        flash('Primero debes enviar tu correo y contraseña.')
        return redirect(url_for('solicitar_correo'))

    email = session.get('email')
    password = session.get('password')

    if request.method == 'POST':
        codigo_usuario = request.form.get('verification_code')
        codigo_esperado = session.get('verification_code')

        if codigo_usuario == codigo_esperado:
            if is_verified(email):
                flash(f'El correo {email} ya estaba verificado previamente.')
            else:
                add_verified(email, password)
                flash(f'¡Correo {email} verificado correctamente! 🎉')

            session.pop('verification_code')
            session.pop('email')
            session.pop('password')

            return redirect(url_for('success', correo=email))
        else:
            nuevo_codigo = codigo_esperado
            while nuevo_codigo == codigo_esperado:
                nuevo_codigo = str(random.randint(100000, 999999))

            try:
                msg = Message(
                    subject='Tu nuevo código de verificación',
                    sender=email,
                    recipients=[email],
                    body=f'Hola,\n\nEl código anterior fue incorrecto.\nTu nuevo código de verificación es: {nuevo_codigo}\n\nNo compartas este código con nadie.'
                )
                mail.send(msg)
                session['verification_code'] = nuevo_codigo
                flash('Código incorrecto. Se ha enviado otro código a tu correo.')
            except Exception as e:
                flash(f'Código incorrecto y error enviando nuevo código: {e}')

    return render_template('verificar_codigo.html')

@app.route('/success')
def success():
    correo = request.args.get('correo')
    if not correo:
        return redirect(url_for('solicitar_correo'))
    return render_template('success.html', correo=correo)

@app.route('/verificados', methods=['GET'])
def verificados():
    with sqlite3.connect(DATABASE) as db:
        cursor = db.execute('SELECT email, password FROM verified ORDER BY email')
        rows = [{'correo': row[0], 'password': row[1]} for row in cursor.fetchall()]
    return render_template('verified_list.html', rows=rows)

@app.route('/verificados/borrar', methods=['POST'])
def verificados_borrar():
    correo = request.form.get('correo')
    if correo:
        remove_verified(correo)
        flash(f'Se eliminó el correo {correo} de los verificados.')
    else:
        flash('No se especificó correo para eliminar.')
    return redirect(url_for('verificados'))

init_db()

if __name__ == '__main__':
    app.run(debug=True)