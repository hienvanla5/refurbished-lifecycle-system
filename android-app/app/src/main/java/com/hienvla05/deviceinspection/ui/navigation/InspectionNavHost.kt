package com.hienvla05.deviceinspection.ui.navigation

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import com.hienvla05.deviceinspection.ui.auth.AuthViewModel
import com.hienvla05.deviceinspection.ui.auth.LoginScreen
import com.hienvla05.deviceinspection.ui.home.TechnicianHomeScreen

@Composable
fun InspectionNavHost(authViewModel: AuthViewModel) {
    val uiState by authViewModel.uiState.collectAsState()
    val navController = rememberNavController()

    if (uiState.isBootstrapping) {
        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background,
        ) {
            Box(contentAlignment = Alignment.Center) {
                CircularProgressIndicator()
            }
        }
        return
    }

    val isAuthenticated = uiState.authenticatedUser != null

    LaunchedEffect(isAuthenticated) {
        val currentRoute = navController.currentBackStackEntry?.destination?.route
        if (isAuthenticated && currentRoute != AppRoutes.TECHNICIAN_HOME) {
            navController.navigate(AppRoutes.TECHNICIAN_HOME) {
                popUpTo(0) { inclusive = true }
            }
        } else if (!isAuthenticated && currentRoute != AppRoutes.LOGIN) {
            navController.navigate(AppRoutes.LOGIN) {
                popUpTo(0) { inclusive = true }
            }
        }
    }

    NavHost(
        navController = navController,
        startDestination = if (isAuthenticated) AppRoutes.TECHNICIAN_HOME else AppRoutes.LOGIN,
    ) {
        composable(AppRoutes.LOGIN) {
            LoginScreen(
                uiState = uiState,
                onUsernameChange = authViewModel::onUsernameChange,
                onPasswordChange = authViewModel::onPasswordChange,
                onSaveApiBaseUrl = authViewModel::onApiBaseUrlSave,
                onTestConnection = authViewModel::testServerConnection,
                onSubmitLogin = authViewModel::submitLogin,
                onSnackbarShown = authViewModel::consumeSnackbar,
            )
        }
        composable(AppRoutes.TECHNICIAN_HOME) {
            TechnicianHomeScreen(
                uiState = uiState,
                onRefreshHealth = authViewModel::refreshHealth,
                onLogout = authViewModel::logout,
                onSnackbarShown = authViewModel::consumeSnackbar,
            )
        }
    }
}
