import sys

with open('app.py', 'r') as f:
    code = f.read()

code = code.replace("render_template('index.html')", "render_template('landing.html', active_page='home')")

if "@app.route('/workout')" not in code:
    workout_route = """
@app.route('/workout')
def workout():
    return render_template('workout.html', active_page='workout')
"""
    code = code.replace("@app.route('/dashboard')", workout_route + "\n@app.route('/dashboard')")

code = code.replace("render_template('dashboard.html')", "render_template('dashboard.html', active_page='dashboard')")
code = code.replace("render_template('profile.html')", "render_template('profile.html', active_page='profile')")
code = code.replace("render_template('video_analysis.html')", "render_template('video_analysis.html', active_page='analysis')")

with open('app.py', 'w') as f:
    f.write(code)

print('Updated app.py')
