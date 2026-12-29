package io.github.aspael.paradgma

import android.app.Application
import io.github.aspael.paradgma.data.Network
import io.github.aspael.paradgma.data.RealNetwork

open class ParadgmaApp : Application() {
    open val network: Network = RealNetwork
}
