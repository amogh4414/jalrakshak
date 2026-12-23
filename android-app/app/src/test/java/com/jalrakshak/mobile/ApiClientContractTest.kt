package com.jalrakshak.mobile

import com.jalrakshak.mobile.data.remote.ApiErrorParser
import com.jalrakshak.mobile.data.remote.ApiResult
import com.jalrakshak.mobile.data.remote.JalRakshakApiClient
import com.jalrakshak.mobile.data.remote.JsonConfig
import com.jalrakshak.mobile.domain.model.*
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

class ApiClientContractTest {

    private lateinit var server: MockWebServer
    private var unauthorizedCalled = false
    private var currentToken: String? = "m1_test_token"
    private lateinit var client: JalRakshakApiClient

    @Before
    fun setup() {
        server = MockWebServer()
        server.start()
        unauthorizedCalled = false
        currentToken = "m1_test_token"
        client = JalRakshakApiClient(
            baseUrlProvider = { server.url("/").toString().trimEnd('/') },
            tokenProvider = { currentToken },
            onUnauthorized = { unauthorizedCalled = true },
        )
    }

    @After
    fun tearDown() {
        server.shutdown()
    }

    @Test
    fun loginSendsCsrfHeaderAndParsesBearerToken() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"access_token":"m1_secret","token_type":"Bearer","expires_in":28800,"user":{"id":"operator-one","role":"operator","status":"active"}}"""
            )
        )
        val res = client.login("Operator-One", "strong-password-123")
        assertTrue(res is ApiResult.Success)
        val recorded = server.takeRequest()
        assertEquals("/api/v1/mobile/login", recorded.path)
        assertEquals("POST", recorded.method)
        assertEquals("1", recorded.getHeader("X-Jalrakshak-Request"))
        assertEquals(null, recorded.getHeader("Authorization"))
        assertTrue(recorded.body.readUtf8().contains("operator-one"))
        assertEquals("m1_secret", (res as ApiResult.Success).data.accessToken)
    }

    @Test
    fun screenSampleSendsBearerAndJobHeaderAndParsesAllFourModels() = runTest {
        val body = """
            {
              "sample_id":"FIELD-104",
              "schema_version":"1",
              "status":"complete",
              "regression":{"status":"ok","reason":null,"artifact_version":"1","target":"ph","unit":"pH","estimate":7.04,"observed":7.2,"residual":0.16},
              "classification":{"status":"ok","reason":null,"artifact_version":"1","dataset_label":0,"score":0.71,"threshold":0.6553},
              "anomaly":{"status":"ok","reason":null,"artifact_version":"1","score":0.52,"cutoff":0.4884,"flag":true,"deviations":[{"feature":"Solids","observed":18000,"training_median":20784.5,"training_q1":15335.5,"training_q3":27071.1,"offset_in_iqrs":-0.24}]},
              "cluster":{"status":"ok","reason":null,"artifact_version":"1","id":1,"label":"Lower dissolved solids profile","comparisons":[{"feature":"Solids","observed":18000,"median":16717.3,"reference_median":20784.6}]},
              "summary":{"action":"Review flagged signals for possible laboratory follow-up.","priority":"review_for_followup","reasons":["Classifier reached threshold."],"data_quality_flags":[],"limitation":"Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water."}
            }
        """.trimIndent()
        server.enqueue(MockResponse().setResponseCode(200).setBody(body))

        val res = client.screenSample(ScreeningDefaults.DEMO_JOB_ID, SampleInput.CONTRACT_EXAMPLE)
        assertTrue(res is ApiResult.Success)
        val req = server.takeRequest()
        assertEquals("/api/v1/screen", req.path)
        assertEquals("Bearer m1_test_token", req.getHeader("Authorization"))
        assertEquals("1", req.getHeader("X-Jalrakshak-Request"))
        assertEquals(ScreeningDefaults.DEMO_JOB_ID, req.getHeader("X-Jalrakshak-Job"))

        val parsed = (res as ApiResult.Success).data
        assertEquals(7.04, parsed.regression.estimate!!, 0.001)
        assertEquals(0, parsed.classification.datasetLabel)
        assertTrue(parsed.anomaly.flag == true)
        assertEquals(1, parsed.anomaly.deviations?.size)
        assertEquals("Lower dissolved solids profile", parsed.cluster.label)
    }

    @Test
    fun csvUploadUsesMultipartFilePart() = runTest {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"schema_version":"1","limitation":"Screening only.","rows":[{"record":1,"sample_id":"FIELD-104","measurements":null,"result":null,"errors":[{"field":"ph","message":"Invalid"}]}]}"""
            )
        )
        val csv = "sample_id,ph,Hardness\nFIELD-104,bad,180".toByteArray()
        val res = client.screenCsvUpload("job-1", "test.csv", csv)
        assertTrue(res is ApiResult.Success)
        val req = server.takeRequest()
        assertEquals("/api/v1/screen-csv/upload", req.path)
        assertTrue(req.getHeader("Content-Type")!!.startsWith("multipart/form-data"))
        assertTrue(req.body.readUtf8().contains("name=\"file\""))
    }

    @Test
    fun unauthorizedTriggersSessionCallback() = runTest {
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"detail":"Expired token"}"""))
        val res = client.getSession()
        assertTrue(res is ApiResult.Error)
        assertTrue((res as ApiResult.Error).isUnauthorized)
        assertTrue(unauthorizedCalled)
    }

    @Test
    fun parsesFieldValidationAndFastApiErrors() {
        val custom = ApiErrorParser.parse(422, """{"detail":[{"field":"ph","message":"Enter a finite pH between 0 and 14."}]}""")
        assertEquals(1, custom.fieldErrors.size)
        assertEquals("ph", custom.fieldErrors.first().field)
        assertFalse(custom.isUnauthorized)

        val conflict = ApiErrorParser.parse(409, """{"detail":"Screen these measurements first."}""")
        assertTrue(conflict.isConflict)
    }

    @Test
    fun serializesAnalystRequestMatchingContract() {
        val req = AnalystRequest(
            mode = AnalystMode.QUESTION.wireValue,
            sample = SampleInput.CONTRACT_EXAMPLE,
            question = "Explain pH estimate",
            useGemini = false,
        )
        val encoded = JsonConfig.instance.encodeToString(AnalystRequest.serializer(), req)
        assertTrue(encoded.contains("\"use_gemini\":false"))
        assertTrue(encoded.contains("\"mode\":\"question\""))
    }

    @Test
    fun parsesComplaintWithPublishedSummaryObjectAndUnixTimestamps() = runTest {
        val body = """
            {
              "id":"CMP-00000001",
              "village_user_id":"village-a",
              "village_name":"North ward",
              "location_details":"School street",
              "affected_area":"North",
              "description":"Cloudy water reported.",
              "observations":"Morning supply",
              "submission_date":"2026-12-23",
              "status":"summary_published",
              "limitation":"Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water.",
              "review_reason":null,
              "reviewed_by":"admin",
              "reviewed_at":1766470000,
              "job_id":null,
              "created":1766460000,
              "updated":1766470000,
              "published_summary":{
                "text":"Confirm the reported change through laboratory screening.",
                "reviewed_by":"admin",
                "reviewed_at":1766470000,
                "limitation":"Screening prototype only. Confirm findings with appropriate laboratory testing. This tool cannot certify drinking water."
              }
            }
        """.trimIndent()
        server.enqueue(MockResponse().setResponseCode(200).setBody(body))

        val res = client.getVillageComplaintDetail("CMP-00000001")
        assertTrue(res is ApiResult.Success)
        val complaint = (res as ApiResult.Success).data
        assertEquals("CMP-00000001", complaint.id)
        assertEquals(ComplaintStatus.SUMMARY_PUBLISHED, complaint.parsedStatus)
        assertEquals("Confirm the reported change through laboratory screening.", complaint.effectivePublishedSummary)
        assertEquals(1766460000L, complaint.created)
    }

    @Test
    fun parsesJobHistoryWithSamplesNextAndAnalystNextCursors() = runTest {
        val body = """
            {
              "job_id":"job-123",
              "samples":[{"id":10,"sample_id":"FIELD-104","user_id":"operator-0","created":1766461000,"measurements":{"ph":7.2,"Hardness":180,"Solids":18000,"Chloramines":7.1,"Sulfate":330,"Conductivity":420,"Organic_carbon":14,"Trihalomethanes":65,"Turbidity":4.2},"result":{"sample_id":"FIELD-104","schema_version":"1","status":"complete","regression":{"status":"ok","target":"ph","unit":"pH","estimate":7.04,"observed":7.2,"residual":0.16},"classification":{"status":"ok","dataset_label":0,"score":0.71,"threshold":0.6553},"anomaly":{"status":"ok","score":0.52,"cutoff":0.4884,"flag":true,"deviations":[]},"cluster":{"status":"ok","id":1,"label":"Lower dissolved solids profile","comparisons":[]},"summary":{"action":"Review","priority":"review_for_followup","reasons":[],"data_quality_flags":[],"limitation":"Screening only."}}}],
              "analyst":[{"id":5,"user_id":"operator-0","created":1766462000,"question":"Why?","result":{"schema_version":"1","mode":"sample","title":"Sample explanation","source":"deterministic","model":null,"fallback_reason":"gemini_disabled_for_request","sample_ids":["FIELD-104"],"sections":[{"id":"review","text":"Review flagged sample."}],"limitation":"Screening only."}}],
              "samples_next":10,
              "analyst_next":5
            }
        """.trimIndent()
        server.enqueue(MockResponse().setResponseCode(200).setBody(body))

        val res = client.getJobHistory("job-123")
        assertTrue(res is ApiResult.Success)
        val history = (res as ApiResult.Success).data
        assertEquals("job-123", history.jobId)
        assertEquals(10L, history.samplesNext)
        assertEquals(5L, history.analystNext)
        assertEquals("Sample explanation", history.analyst.first().effectiveResponse?.title)
    }

    @Test
    fun parsesAdminOverviewAndOperatorRequestsExactFields() = runTest {
        val overviewBody = """
            {
              "pending_village_registrations":2,
              "approved_villages":4,
              "rejected_villages":1,
              "active_operators":3,
              "disabled_operators":0,
              "operational_jobs":5,
              "demo_jobs":1,
              "operational_samples":12,
              "demo_samples":5,
              "complaints_by_status":{"submitted":2,"under_review":1,"approved":1},
              "operator_requests_by_status":{"open":3,"in_review":1,"resolved":2},
              "demo_job_id":"demo-default-water-screening",
              "limitation":"Screening only."
            }
        """.trimIndent()
        server.enqueue(MockResponse().setResponseCode(200).setBody(overviewBody))
        val overviewRes = client.getAdminOverview()
        assertTrue(overviewRes is ApiResult.Success)
        val overview = (overviewRes as ApiResult.Success).data
        assertEquals(2, overview.pendingVillageRegistrations)
        assertEquals(3, overview.openComplaintsCount)
        assertEquals(6, overview.totalJobsCount)
        assertEquals(4, overview.pendingRequestsCount)

        val reqBody = """
            {
              "requests":[
                {"id":"REQ-0001","job_id":"job-123","job_name":"North Ward","job_is_demo":false,"user_id":"operator-0","category":"additional_lab_testing","title":"Confirm Sulfate","details":"Need lab check","status":"approved","admin_response":"Approved for lab","responded_by":"admin","responded_at":1766471000,"created":1766465000}
              ]
            }
        """.trimIndent()
        server.enqueue(MockResponse().setResponseCode(200).setBody(reqBody))
        val reqRes = client.getAdminOperatorRequests()
        assertTrue(reqRes is ApiResult.Success)
        assertEquals("Approved for lab", (reqRes as ApiResult.Success).data.requests.first().effectiveResponse)
    }
}
