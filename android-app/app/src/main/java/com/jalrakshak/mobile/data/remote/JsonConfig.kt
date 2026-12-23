package com.jalrakshak.mobile.data.remote

import kotlinx.serialization.json.Json

object JsonConfig {
    val instance: Json = Json {
        ignoreUnknownKeys = true
        isLenient = true
        explicitNulls = true
        encodeDefaults = true
        coerceInputValues = true
    }
}
