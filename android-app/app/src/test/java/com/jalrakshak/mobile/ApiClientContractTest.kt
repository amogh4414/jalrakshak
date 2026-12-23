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
}
