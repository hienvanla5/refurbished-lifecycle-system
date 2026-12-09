package com.hienvla05.deviceinspection

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.viewmodel.compose.viewModel
import com.hienvla05.deviceinspection.ui.AppContainer
import com.hienvla05.deviceinspection.ui.auth.AuthViewModel
import com.hienvla05.deviceinspection.ui.navigation.InspectionNavHost
import com.hienvla05.deviceinspection.ui.theme.DeviceInspectionTheme

class MainActivity : ComponentActivity() {

    private val appContainer by lazy { AppContainer.getInstance(applicationContext) }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            DeviceInspectionTheme {
                val authViewModel: AuthViewModel = viewModel(
                    factory = AuthViewModel.Factory(appContainer.authRepository),
                )
                InspectionNavHost(
                    authViewModel = authViewModel,
                    deviceRepository = appContainer.deviceRepository,
                    inspectionRepository = appContainer.inspectionRepository,
                    warrantyRepository = appContainer.warrantyRepository,
                    aiAssistantRepository = appContainer.aiAssistantRepository,
                    draftStore = appContainer.draftStore,
                    syncScheduler = appContainer.syncScheduler,
                    offlineSyncEngine = appContainer.offlineSyncEngine,
                )
            }
        }
    }
}
