pipeline {
    agent any
    options { disableConcurrentBuilds(); timestamps(); skipDefaultCheckout(true) }
    parameters {
        booleanParam(name: 'DEPLOY', defaultValue: false, description: 'Deploy to local port 8091 after CI passes')
    }
    environment {
        BACKEND_IMAGE = "freshmart-backend:ci-${BUILD_NUMBER}"
        FRONTEND_IMAGE = "freshmart-frontend:ci-${BUILD_NUMBER}"
        TEST_IMAGE = "freshmart-test:ci-${BUILD_NUMBER}"
    }
    stages {
        stage('Checkout') {
            steps {
                checkout scm
                bat 'docker version && docker compose version'
                script { env.POSTGRES_PASSWORD = powershell(returnStdout: true, script: '[guid]::NewGuid().ToString("N")').trim() }
            }
        }
        stage('Build') {
            steps { bat 'docker compose -p freshmart-ci-%BUILD_NUMBER% build backend frontend test' }
        }
        stage('Unit Tests') {
            steps { bat 'docker compose -p freshmart-ci-%BUILD_NUMBER% run --rm --no-deps test pytest -q tests/test_unit.py' }
        }
        stage('Integration Tests') {
            steps {
                bat 'docker compose -p freshmart-ci-%BUILD_NUMBER% up -d --wait db backend'
                bat 'docker compose -p freshmart-ci-%BUILD_NUMBER% run --rm --no-deps test pytest -q tests/test_integration.py'
            }
        }
        stage('SAST') {
            steps { bat 'docker compose -p freshmart-ci-%BUILD_NUMBER% run --rm --no-deps test bandit app.py init_db.py -ll -ii' }
        }
        stage('Deploy') {
            when { expression { params.DEPLOY } }
            steps {
                withCredentials([string(credentialsId: 'freshmart-db-password', variable: 'POSTGRES_PASSWORD')]) {
                    withEnv(['APP_PORT=8091']) {
                        bat 'docker compose -p freshmart-live up -d --no-build --wait db backend frontend'
                        powershell '$ErrorActionPreference = "Stop"; Invoke-RestMethod http://127.0.0.1:8091/health | ConvertTo-Json'
                    }
                }
            }
        }
    }
    post {
        always {
            script {
                if (env.POSTGRES_PASSWORD) {
                    bat 'docker compose -p freshmart-ci-%BUILD_NUMBER% down -v --remove-orphans'
                }
            }
        }
    }
}
