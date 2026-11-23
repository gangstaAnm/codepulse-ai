"""
CodePulse AI - Main Application Entry Point.
Multi-Language AI Code Quality, Security & Repository Intelligence Platform.
"""
from flask import Flask, render_template
from flask_cors import CORS
from api.routes import api_bp
from api.auth_routes import auth_bp
from api.profile_routes import profile_bp
from api.project_routes import project_bp
from api.github_routes import github_bp
from db.auth_service import AuthService
from db.seed_data import SeedDataManager
from config import Config

def create_app():
    app = Flask(
        __name__,
        template_folder="frontend/templates",
        static_folder="frontend/static"
    )
    app.config.from_object(Config)
    app.config["TEMPLATES_AUTO_RELOAD"] = True
    app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

    @app.after_request
    def disable_browser_cache(response):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, post-check=0, pre-check=0, max-age=0"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "-1"
        return response

    @app.context_processor
    def inject_asset_version():
        import time
        return dict(asset_v=str(int(time.time())))
    
    # Enable CORS for REST clients
    CORS(app)

    # Initialize development seed users & demo projects
    AuthService.init_seed_users()
    SeedDataManager.ensure_seeded()

    # Register API blueprints
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(profile_bp, url_prefix="/api/profile")
    app.register_blueprint(project_bp, url_prefix="/api/projects")
    app.register_blueprint(github_bp, url_prefix="/api/github")

    # Frontend Navigation View Routes (Single-Page App Controller)
    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/favicon.ico")
    def favicon():
        from flask import send_from_directory
        return send_from_directory("frontend/static", "favicon.svg", mimetype="image/svg+xml")

    @app.route("/login")
    @app.route("/signup")
    @app.route("/dashboard")
    @app.route("/projects")
    @app.route("/projects/<path:path>")
    @app.route("/profile")
    @app.route("/settings")
    @app.route("/reports")
    @app.route("/privacy")
    @app.route("/terms")
    def spa_routes(path=""):
        return render_template("index.html")

    return app

if __name__ == "__main__":
    app = create_app()
    print("\n" + "="*60)
    print(f">> CODEPULSE AI - Server Running on http://localhost:{Config.PORT}")
    print(">> Platform: Multi-Language Code Quality, Security & Project Intelligence")
    print("="*60 + "\n")
    app.run(host="0.0.0.0", port=Config.PORT, debug=False, use_reloader=False)
