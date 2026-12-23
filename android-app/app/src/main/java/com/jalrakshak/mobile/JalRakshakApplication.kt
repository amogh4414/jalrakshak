package com.jalrakshak.mobile

import android.app.Application
import com.jalrakshak.mobile.data.remote.JalRakshakApiClient
import com.jalrakshak.mobile.data.repository.AdminRepository
import com.jalrakshak.mobile.data.repository.AuthRepository
import com.jalrakshak.mobile.data.repository.CommunityRepository
import com.jalrakshak.mobile.data.repository.OperatorRepository
import com.jalrakshak.mobile.data.session.SessionManager

class AppContainer(application: Application) {
    val sessionManager = SessionManager(application)

    lateinit var authRepository: AuthRepository
        private set

    val apiClient = JalRakshakApiClient(
        baseUrlProvider = { sessionManager.baseUrl.value },
        tokenProvider = { sessionManager.getValidToken() },
        onUnauthorized = {
            if (::authRepository.isInitialized) {
                authRepository.handleUnauthorized()
            }
        },
    )

    init {
        authRepository = AuthRepository(apiClient, sessionManager)
    }

    val communityRepository = CommunityRepository(apiClient)
    val operatorRepository = OperatorRepository(apiClient)
    val adminRepository = AdminRepository(apiClient)
}

class JalRakshakApplication : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
