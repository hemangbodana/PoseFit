import sys

with open('app.py', 'r') as f:
    code = f.read()

library_route = """
@app.route('/exercise_library')
def exercise_library():
    return render_template('exercises.html', active_page='exercises')
"""

if "@app.route('/exercise_library')" not in code:
    code = code.replace("@app.route('/dashboard')", library_route + "\n@app.route('/dashboard')")
    with open('app.py', 'w') as f:
        f.write(code)
    print('Added exercise_library route')
