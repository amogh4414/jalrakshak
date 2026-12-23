package com.jalrakshak.mobile.ui.navigation

object Routes {
    // Auth
    const val LOGIN = "auth/login"
    const val REGISTER = "auth/register"

    // Community / Village
    const val COMMUNITY_HOME = "community/home"
    const val COMMUNITY_REPORT = "community/report"
    const val COMMUNITY_FINDINGS = "community/findings"
    const val COMMUNITY_COMPLAINT_DETAIL = "community/complaint/{id}"
    fun complaintDetail(id: String): String = "community/complaint/$id"

    // Operator
    const val OPERATOR_HOME = "operator/home"
    const val OPERATOR_MEASURE = "operator/measure"
    const val OPERATOR_RESULTS = "operator/results"
    const val OPERATOR_ANALYST = "operator/analyst"
    const val OPERATOR_REQUESTS = "operator/requests"

    // Admin
    const val ADMIN_OVERVIEW = "admin/overview"
    const val ADMIN_REGISTRATIONS = "admin/registrations"
    const val ADMIN_COMPLAINTS = "admin/complaints"
    const val ADMIN_JOBS = "admin/jobs"
    const val ADMIN_REQUESTS = "admin/requests"
}
