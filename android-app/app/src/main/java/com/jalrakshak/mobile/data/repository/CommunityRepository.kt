package com.jalrakshak.mobile.data.repository

import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.remote.JalRakshakApiClient
import com.jalrakshak.mobile.domain.model.Complaint
import com.jalrakshak.mobile.domain.model.ComplaintsListResponse
import com.jalrakshak.mobile.domain.model.CreateComplaintRequest

class CommunityRepository(private val api: JalRakshakApiClient) {
    suspend fun getComplaints(): ApiResult<ComplaintsListResponse> = api.getVillageComplaints()

    suspend fun getComplaintDetail(id: String): ApiResult<Complaint> = api.getVillageComplaintDetail(id)

    suspend fun submitComplaint(request: CreateComplaintRequest): ApiResult<Complaint> =
        api.submitComplaint(request)
}
