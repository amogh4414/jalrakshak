package com.jalrakshak.mobile

import com.jalrakshak.mobile.data.session.ServerUrlPolicy
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SessionManagerLogicTest {

    @Test
    fun allowsHttpsAndStripsTrailingSlash() {
        val result = ServerUrlPolicy.normalizeAndValidate("https://demo-8000.devtunnels.ms/")
        assertTrue(result.isSuccess)
        assertEquals("https://demo-8000.devtunnels.ms", result.getOrNull())
    }

    @Test
    fun allowsLocalLoopbackHttpForDevelopment() {
        assertTrue(ServerUrlPolicy.normalizeAndValidate("http://127.0.0.1:8000").isSuccess)
        assertTrue(ServerUrlPolicy.normalizeAndValidate("http://10.0.2.2:8000/").isSuccess)
        assertTrue(ServerUrlPolicy.normalizeAndValidate("http://localhost:8000").isSuccess)
    }

    @Test
    fun rejectsRemotePlainHttp() {
        assertTrue(ServerUrlPolicy.normalizeAndValidate("http://example.com:8000").isFailure)
    }

    @Test
    fun detectsExpiredTokens() {
        assertTrue(ServerUrlPolicy.isExpired(expiresAtEpochMs = 1_000L, nowEpochMs = 1_000L))
        assertTrue(ServerUrlPolicy.isExpired(expiresAtEpochMs = 999L, nowEpochMs = 1_000L))
        assertFalse(ServerUrlPolicy.isExpired(expiresAtEpochMs = 2_000L, nowEpochMs = 1_000L))
    }
}
