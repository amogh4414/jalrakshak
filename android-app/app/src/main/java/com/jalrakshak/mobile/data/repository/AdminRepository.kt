package com.jalrakshak.mobile.data.repository

import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.remote.JalRakshakApiClient
import com.jalrakshak.mobile.domain.model.*
import kotlinx.serialization.json.JsonElement

class AdminRepository(private val api: JalRakshakApiClient) {
    suspend fun getOverview(): ApiResult<AdminOverviewResponse> = api.getAdminOverview()
    suspend fun getRegistrations(status: String = "pending"): ApiResult<RegistrationsListResponse> =
        api.getAdminRegistrations(status)
    suspend fun reviewRegistration(userId: String, decision: String, reason: String?): ApiResult<UserProfile> =
        api.reviewRegistration(userId, ReviewRegistrationRequest(decision, reason?.trim()?.takeIf { it.isNotEmpty() }))
    suspend fun getUsers(role: String = "", status: String = ""): ApiResult<UsersListResponse> =
        api.getAdminUsers(role, status)
    suspend fun createOperator(userId: String, password: String, displayName: String?, assignDemo: Boolean): ApiResult<UserProfile> =
        api.createOperator(CreateOperatorPayload(userId.trim().lowercase(), password, displayName?.trim()?.takeIf { it.isNotEmpty() }, assignDemo))
    suspend fun updateUserStatus(userId: String, status: String): ApiResult<UserProfile> =
        api.updateUserStatus(userId, status)
    suspend fun getComplaints(status: String = ""): ApiResult<ComplaintsListResponse> =
        api.getAdminComplaints(status)
    suspend fun reviewComplaint(complaintId: String, decision: String, reason: String?): ApiResult<Complaint> =
        api.reviewComplaint(complaintId, ReviewComplaintRequest(decision, reason?.trim()?.takeIf { it.isNotEmpty() }))
    suspend fun createJobFromComplaint(complaintId: String, name: String?, operatorUserId: String?): ApiResult<CreateJobFromComplaintResponse> =
        api.createJobFromComplaint(
            complaintId,
            CreateJobFromComplaintRequest(
                name = name?.trim()?.takeIf { it.isNotEmpty() },
                operatorUserId = operatorUserId?.trim()?.lowercase()?.takeIf { it.isNotEmpty() },
            ),
        )
    suspend fun getJobs(): ApiResult<JobsListResponse> = api.getAdminJobs()
    suspend fun createJob(name: String): ApiResult<JobInfo> = api.createJob(name)
    suspend fun assignOperator(jobId: String, userId: String): ApiResult<Unit> = api.assignOperator(jobId, userId)
    suspend fun unassignOperator(jobId: String, userId: String): ApiResult<Unit> = api.unassignOperator(jobId, userId)
    suspend fun getOperatorRequests(status: String = ""): ApiResult<OperatorRequestsResponse> =
        api.getAdminOperatorRequests(status)
    suspend fun respondOperatorRequest(requestId: String, status: String, response: String): ApiResult<OperatorRequest> =
        api.respondOperatorRequest(requestId, RespondOperatorRequestPayload(status, response.trim()))
    suspend fun publishJobSummary(jobId: String, summaryText: String, publish: Boolean = true): ApiResult<JsonElement> =
        api.publishJobSummary(jobId, summaryText, publish)
}
